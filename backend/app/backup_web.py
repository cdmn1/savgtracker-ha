import re
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.config import get_settings
from app.services.backups import BackupError, create_backup, list_backups, restore_backup

router = APIRouter(tags=["backups"])
templates = Environment(
    loader=FileSystemLoader(Path(__file__).resolve().parent / "templates"),
    autoescape=select_autoescape(["html"]),
)


@router.get("/backups")
async def backup_page(request: Request):
    return HTMLResponse(templates.get_template("backups.html").render(
        request=request,
        settings=get_settings(),
        backups=list_backups(),
        success=request.query_params.get("created") or ("Restore completed. A safety backup was created first." if request.query_params.get("restored") else None),
        error=None,
    ))


@router.post("/backups/create")
async def backup_create(request: Request):
    form = await request.form()
    try:
        path = await create_backup(include_artwork=form.get("include_artwork") == "on")
    except BackupError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return RedirectResponse("/backups?created=" + path.name, status_code=303)


@router.get("/backups/download/{filename}")
async def backup_download(filename: str):
    if not re.fullmatch(r"savgtracker-[0-9]{8}-[0-9]{6}\\.tar\\.gz", filename):
        raise HTTPException(status_code=404, detail="Backup not found")
    path = Path(get_settings().backup_dir) / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Backup not found")
    return FileResponse(path, filename=filename, media_type="application/gzip")


@router.post("/backups/restore/{filename}")
async def backup_restore(filename: str, request: Request):
    if not re.fullmatch(r"savgtracker-[0-9]{8}-[0-9]{6}\\.tar\\.gz", filename):
        raise HTTPException(status_code=404, detail="Backup not found")
    path = Path(get_settings().backup_dir) / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Backup not found")
    form = await request.form()
    if form.get("confirm") != "yes":
        raise HTTPException(status_code=400, detail="Explicit restore confirmation is required")
    try:
        await restore_backup(path)
    except BackupError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return RedirectResponse("/backups?restored=1", status_code=303)
