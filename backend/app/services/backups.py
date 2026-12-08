import asyncio
import json
import shutil
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path

from app.core.config import get_settings


class BackupError(RuntimeError):
    """A backup or restore operation failed safely."""


def backup_folders() -> tuple[Path, Path, Path]:
    settings = get_settings()
    root = Path(settings.backup_dir).resolve()
    artwork = Path(settings.artwork_dir).resolve()
    exports = Path(settings.export_dir).resolve()
    for folder in (root, artwork, exports):
        folder.mkdir(parents=True, exist_ok=True)
    return root, artwork, exports


def list_backups() -> list[dict]:
    root, _, _ = backup_folders()
    files = sorted(
        root.glob("savgtracker-*.tar.gz"),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )
    return [
        {
            "name": item.name,
            "size": item.stat().st_size,
            "created": datetime.fromtimestamp(item.stat().st_mtime).astimezone(),
        }
        for item in files
    ]


async def _run(*args: str) -> None:
    process = await asyncio.create_subprocess_exec(
        *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    _, stderr = await process.communicate()
    if process.returncode:
        message = stderr.decode("utf-8", errors="replace")[-3000:]
        raise BackupError(message or "Backup command failed")


async def create_backup(include_artwork: bool = False) -> Path:
    root, artwork, _ = backup_folders()
    stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    final_path = root / f"savgtracker-{stamp}.tar.gz"
    database_url = get_settings().database_url.replace("+asyncpg", "")
    with tempfile.TemporaryDirectory(prefix="savgtracker-backup-") as temp:
        temp_dir = Path(temp)
        dump_path = temp_dir / "database.dump"
        await _run(
            "pg_dump", "--format=custom", "--no-owner", "--no-acl",
            "--file", str(dump_path), database_url,
        )
        manifest = {
            "format": 1,
            "created_at": datetime.now().astimezone().isoformat(),
            "database_dump": "database.dump",
            "artwork_included": include_artwork,
        }
        (temp_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        partial = final_path.with_suffix(".tar.gz.part")
        try:
            with tarfile.open(partial, "w:gz") as archive:
                archive.add(dump_path, arcname="database.dump")
                archive.add(temp_dir / "manifest.json", arcname="manifest.json")
                if include_artwork and artwork.exists():
                    archive.add(artwork, arcname="artwork")
            partial.replace(final_path)
        finally:
            partial.unlink(missing_ok=True)
    settings = get_settings()
    backups = list(root.glob("savgtracker-*.tar.gz"))
    backups.sort(key=lambda item: item.stat().st_mtime, reverse=True)
    for old in backups[max(1, settings.backup_retention):]:
        old.unlink(missing_ok=True)
    return final_path


async def validate_backup(path: Path) -> tuple[Path, Path | None]:
    if not path.is_file() or path.suffixes[-2:] != [".tar", ".gz"]:
        raise BackupError("Select a valid SAVG Tracker compressed backup")
    with tempfile.TemporaryDirectory(prefix="savgtracker-restore-check-") as temp:
        temp_dir = Path(temp)
        try:
            with tarfile.open(path, "r:gz") as archive:
                members = archive.getmembers()
                allowed = {"database.dump", "manifest.json"}
                if any(
                    member.name not in allowed
                    and member.name != "artwork"
                    and not member.name.startswith("artwork/")
                    for member in members
                ):
                    raise BackupError("Backup contains an unexpected file path")
                for member in members:
                    if not member.isfile():
                        continue
                    target = (temp_dir / member.name).resolve()
                    if temp_dir.resolve() not in target.parents:
                        raise BackupError("Backup contains an unsafe path")
                archive.extractall(temp_dir, filter="data")
        except (tarfile.TarError, OSError) as exc:
            raise BackupError("The selected backup archive is damaged") from exc
        dump = temp_dir / "database.dump"
        manifest = temp_dir / "manifest.json"
        if not dump.is_file() or not manifest.is_file():
            raise BackupError("Backup is missing its database or manifest")
        try:
            metadata = json.loads(manifest.read_text(encoding="utf-8"))
        except (ValueError, OSError) as exc:
            raise BackupError("Backup manifest is invalid") from exc
        if metadata.get("format") != 1:
            raise BackupError("This backup format is not supported")
        await _run("pg_restore", "--list", str(dump))
        # Copy validated files out before the temporary directory is removed.
        permanent = Path(tempfile.mkdtemp(prefix="savgtracker-restore-"))
        copied_dump = permanent / "database.dump"
        shutil.copy2(dump, copied_dump)
        copied_art = temp_dir / "artwork"
        copied_art_target = permanent / "artwork" if copied_art.is_dir() else None
        if copied_art_target:
            shutil.copytree(copied_art, copied_art_target)
        return copied_dump, copied_art_target


async def restore_backup(path: Path) -> None:
    dump, artwork = await validate_backup(path)
    try:
        # A safety backup is always created before the selected dump is applied.
        await create_backup(include_artwork=True)
        database_url = get_settings().database_url.replace("+asyncpg", "")
        await _run(
            "pg_restore", "--clean", "--if-exists", "--no-owner", "--no-acl",
            "--dbname", database_url, str(dump)
        )
        alembic_config = Path(__file__).resolve().parents[2] / "alembic.ini"
        await _run("alembic", "-c", str(alembic_config), "upgrade", "head")
        if artwork:
            _, target, _ = backup_folders()
            shutil.copytree(artwork, target, dirs_exist_ok=True)
    finally:
        shutil.rmtree(dump.parent, ignore_errors=True)
