from __future__ import annotations

import csv
import json
import re
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import UploadFile

from app.core.config import get_settings
from app.db.session import get_session
from app.models.collection import CollectionEntry, TrackerStatus
from app.models.taxonomy import ItemType, MediaFormat, Region, System
from app.services.backups import BackupError, create_backup
from app.services.spreadsheet_migration import prepare_migration, read_main_sheet

router = APIRouter(tags=["spreadsheet migration"])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))
MAX_UPLOAD_BYTES = 20 * 1024 * 1024


def _state_path(token: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}", token):
        raise HTTPException(status_code=400, detail="Invalid migration session")
    root = Path("/tmp/savgtracker-migration-previews")
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    return root / f"spreadsheet-migration-{token}.json"


def _status(value: Any) -> str:
    if value is True:
        return "yes"
    if value is False:
        return "no"
    if value is None:
        return "na"
    if str(value).strip().casefold() in {"", "n/a", "na", "n.a.", "none", "null"}:
        return "na"
    return "yes"


def _optional_value(value: Any) -> str | None:
    if value is None or isinstance(value, bool):
        return None
    result = str(value).strip()
    if not result or result.casefold() in {"n/a", "na", "n.a.", "none", "null"}:
        return None
    return result


def _combined_flyer_catalog(row: dict[str, Any]) -> tuple[str, str | None]:
    flyer = _status(row.get("Flyer"))
    catalog = _status(row.get("Catalog"))
    if "yes" in {flyer, catalog}:
        status = "yes"
    elif flyer == catalog == "no":
        status = "no"
    else:
        status = "na"
    descriptions = [
        _optional_value(row.get("FlyerDecription")),
        _optional_value(row.get("CatalogDescription")),
    ]
    description = "; ".join(dict.fromkeys(item for item in descriptions if item)) or None
    return status, description


def _region_for_code(code: str, name: str) -> Region:
    return Region(code=code, name=name, sort_order=90)


async def _ensure_taxonomies(
    session: AsyncSession,
    rows: list[dict[str, Any]],
) -> tuple[dict[str, System], dict[str, Region], dict[str, MediaFormat], dict[str, ItemType]]:
    systems = list((await session.scalars(select(System))).all())
    system_map = {item.name.casefold(): item for item in systems}
    system_names = sorted({
        row["normalized_system"] for row in rows if row.get("normalized_system")
    })
    for name in system_names:
        if name.casefold() not in system_map:
            item = System(name=name, sort_order=100)
            session.add(item)
            system_map[name.casefold()] = item

    regions = list((await session.scalars(select(Region))).all())
    region_map = {item.code: item for item in regions}
    region_specs: dict[str, str] = {}
    for row in rows:
        details = row.get("normalized_region")
        if details:
            region_specs[details[0]] = details[1]
    for code, name in sorted(region_specs.items()):
        if code not in region_map:
            item = _region_for_code(code, name)
            session.add(item)
            region_map[code] = item

    media_formats = list((await session.scalars(select(MediaFormat))).all())
    media_map = {item.name.casefold(): item for item in media_formats}
    media_names = sorted({
        row["normalized_media"] for row in rows if row.get("normalized_media")
    })
    used_codes = {item.code for item in media_formats}
    for name in media_names:
        if name.casefold() in media_map:
            continue
        base_code = re.sub(r"[^A-Z0-9]+", "_", name.upper()).strip("_")[:55] or "IMPORT"
        code = base_code
        suffix = 2
        while code in used_codes:
            code = f"{base_code[:52]}_{suffix}"
            suffix += 1
        used_codes.add(code)
        item = MediaFormat(code=code, name=name, sort_order=100)
        session.add(item)
        media_map[name.casefold()] = item

    item_types = list((await session.scalars(select(ItemType))).all())
    roots = {item.code: item for item in item_types if item.parent_id is None}
    if "SOFTWARE" not in roots or "HARDWARE" not in roots:
        raise ValueError("The standard Software and Hardware item types are missing")
    children = {
        (item.parent_id, item.code): item for item in item_types if item.parent_id is not None
    }
    wanted = {
        ("SOFTWARE", "OTHER"),
        ("HARDWARE", "CONSOLE"),
        ("HARDWARE", "PERIPHERAL_CONTROLLER"),
        ("HARDWARE", "PERIPHERAL_MEMORY_CARD"),
        ("HARDWARE", "PERIPHERAL_OTHER"),
        ("HARDWARE", "ACCESSORY"),
        ("HARDWARE", "OTHER"),
    }
    for parent_code, child_code in wanted:
        parent = roots[parent_code]
        if (parent.id, child_code) not in children:
            item = ItemType(
                parent_id=parent.id,
                code=child_code,
                name={
                    "OTHER": "Other",
                    "CONSOLE": "Console",
                    "PERIPHERAL_CONTROLLER": "Peripheral — Controller",
                    "PERIPHERAL_MEMORY_CARD": "Peripheral — Memory Card",
                    "PERIPHERAL_OTHER": "Peripheral — Other",
                    "ACCESSORY": "Accessory",
                }[child_code],
                sort_order=100,
            )
            session.add(item)
            children[(parent.id, child_code)] = item
    await session.flush()

    type_map = {}
    for (parent_id, code), item in children.items():
        type_map[f"{parent_id}:{code}"] = item
    root_ids = {code: item.id for code, item in roots.items()}
    for key in list(type_map):
        parent_id, code = key.split(":", 1)
        type_map[key] = children[(uuid.UUID(parent_id), code)]
    type_map["SOFTWARE:OTHER"] = children[(root_ids["SOFTWARE"], "OTHER")]
    for code in (
        "CONSOLE", "PERIPHERAL_CONTROLLER", "PERIPHERAL_MEMORY_CARD",
        "PERIPHERAL_OTHER", "ACCESSORY", "OTHER",
    ):
        type_map[f"HARDWARE:{code}"] = children[(root_ids["HARDWARE"], code)]
    await session.flush()
    return system_map, region_map, media_map, type_map


@router.get("/collection/migration")
async def spreadsheet_migration_page(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    current_count = await session.scalar(
        select(func.count()).select_from(CollectionEntry)
    ) or 0
    return templates.TemplateResponse(
        request=request,
        name="spreadsheet_migration.html",
        context={"error": None, "current_count": current_count},
    )


@router.post("/collection/migration/preview")
async def spreadsheet_migration_preview(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    form = await request.form()
    upload = form.get("spreadsheet")
    if not isinstance(upload, UploadFile) or not upload.filename:
        raise HTTPException(status_code=400, detail="Choose an ODS spreadsheet to upload")
    if Path(upload.filename).suffix.casefold() != ".ods":
        raise HTTPException(status_code=400, detail="Please upload the original .ods file")
    payload = await upload.read(MAX_UPLOAD_BYTES + 1)
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="The spreadsheet exceeds the 20 MB upload limit",
        )
    try:
        prepared = prepare_migration(read_main_sheet(payload))
    except ValueError as exc:
        return templates.TemplateResponse(
            request=request,
            name="spreadsheet_migration.html",
            context={"error": str(exc), "current_count": 0},
            status_code=400,
        )
    token = uuid.uuid4().hex
    state = {
        "filename": Path(upload.filename).name,
        "prepared": prepared,
        "created_at": datetime.now().astimezone().isoformat(),
    }
    _state_path(token).write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    current_count = await session.scalar(
        select(func.count()).select_from(CollectionEntry)
    ) or 0
    sample = prepared["rows"][:20]
    return templates.TemplateResponse(
        request=request,
        name="spreadsheet_migration_preview.html",
        context={
            "token": token,
            "filename": state["filename"],
            "prepared": prepared,
            "sample": sample,
            "current_count": current_count,
            "error": None,
        },
    )


@router.post("/collection/migration/confirm")
async def spreadsheet_migration_confirm(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    form = await request.form()
    token = str(form.get("token") or "")
    state_file = _state_path(token)
    if not state_file.is_file():
        raise HTTPException(
            status_code=410,
            detail="This migration preview has expired. Upload the file again.",
        )
    if form.get("replace_confirm") != "on":
        raise HTTPException(
            status_code=400,
            detail="Confirm that the existing test collection can be replaced",
        )
    state = json.loads(state_file.read_text(encoding="utf-8"))
    created_at = datetime.fromisoformat(state["created_at"])
    if datetime.now().astimezone() - created_at > timedelta(hours=1):
        state_file.unlink(missing_ok=True)
        raise HTTPException(
            status_code=410,
            detail="This migration preview has expired. Upload the file again.",
        )
    prepared = state["prepared"]
    rows = prepared["rows"]
    try:
        backup_path = await create_backup(include_artwork=True)
    except BackupError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Safety backup failed; nothing was changed: {exc}",
        ) from exc

    try:
        system_map, region_map, media_map, type_map = await _ensure_taxonomies(session, rows)
        # Clear only collection-copy data. Taxonomies, catalogue data, backups and artwork remain.
        await session.execute(text(
            "UPDATE collection_entries SET related_entry_id = NULL, relationship_kind = NULL"
        ))
        await session.execute(text("DELETE FROM collection_entries"))

        default_currency = await session.scalar(text(
            "SELECT value #>> '{}' FROM app_settings WHERE key = 'default_currency'"
        )) or "EUR"
        entries: list[CollectionEntry] = []
        content_batches: dict[str, list[dict[str, Any]]] = {
            key: [] for key in (
                "box", "manual", "manual_pt", "obi", "media", "sleeve",
                "registration_card", "flyer_catalog",
            )
        }
        for row in rows:
            root_code, child_code = row["normalized_type"]
            item_type = type_map[f"{root_code}:{child_code}"]
            region_details = row.get("normalized_region")
            region = region_map.get(region_details[0]) if region_details else None
            system = (
                system_map.get(row["normalized_system"].casefold())
                if row.get("normalized_system") else None
            )
            media = (
                media_map.get(row["normalized_media"].casefold())
                if row.get("normalized_media") else None
            )
            condition = row.get("normalized_condition")
            if condition and condition not in {
                "Sealed", "Mint", "Very good", "Good", "Reasonable", "Poor", "Terrible"
            }:
                condition = None
            price = row.get("normalized_price")
            entry = CollectionEntry(
                id=uuid.uuid4(),
                entry_number=row["entry_number"],
                display_name=str(row["Name"]).strip(),
                friendly_name=_optional_value(row.get("Subname")),
                item_type_id=item_type.id,
                system_id=system.id if system else None,
                region_id=region.id if region else None,
                release_year=row.get("normalized_release_year"),
                publisher=_optional_value(row.get("Publisher")),
                genre=row.get("normalized_genre"),
                condition=condition,
                purchase_price=price,
                purchase_currency=default_currency if price else None,
                purchase_date=(
                    date.fromisoformat(row["normalized_purchase_date"])
                    if row.get("normalized_purchase_date") else None
                ),
                vendor=_optional_value(row.get("Vendor")),
                comments=_optional_value(row.get("Comments")),
                last_audited_at=(
                    date.fromisoformat(row["normalized_audit_date"])
                    if row.get("normalized_audit_date") else None
                ),
                pricecharting_status=TrackerStatus(_status(row.get("PriceCharting"))),
                barcode=_optional_value(row.get("Barcode")),
                product_code=_optional_value(row.get("ItemCode")),
            )
            if media:
                entry.media_formats = [media]
            entries.append(entry)

            source_fields = {
                "box": row.get("Box"),
                "manual": row.get("Manual"),
                "manual_pt": row.get("Manualpt"),
                "obi": row.get("Obi"),
                "sleeve": row.get("Sleeve"),
                "registration_card": row.get("RegCard"),
            }
            for component, source_value in source_fields.items():
                description = None
                if (
                    component == "sleeve"
                    and isinstance(source_value, str)
                    and source_value.strip().casefold() == "repro"
                ):
                    description = "REPRO"
                content_batches[component].append({
                    "entry_id": entry.id,
                    "component": component,
                    "status": _status(source_value),
                    "description": description,
                })
            flyer_status, flyer_description = _combined_flyer_catalog(row)
            content_batches["flyer_catalog"].append({
                "entry_id": entry.id,
                "component": "flyer_catalog",
                "status": flyer_status,
                "description": flyer_description,
            })
            content_batches["media"].append({
                "entry_id": entry.id,
                "component": "media",
                "status": "na",
                "description": None,
            })

        session.add_all(entries)
        await session.flush()
        for component, batch in content_batches.items():
            await session.execute(text("""
                UPDATE entry_contents
                SET status = CAST(:status AS content_status), description = :description
                WHERE collection_entry_id = :entry_id AND component_key = :component
            """), batch)
        await session.commit()
    except (ValueError, SQLAlchemyError, KeyError) as exc:
        await session.rollback()
        raise HTTPException(
            status_code=400,
            detail=f"Migration was not committed; the previous collection remains intact. {exc}",
        ) from exc

    report_name = f"spreadsheet-migration-report-{datetime.now().strftime('%Y%m%d-%H%M%S')}.csv"
    report_path = Path(get_settings().export_dir).resolve() / report_name
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "Status", "Spreadsheet row", "Original item number",
            "Assigned item number", "Name", "Reason",
        ])
        number_adjustments = {
            item["sheet_row"]: item for item in prepared["number_adjustments"]
        }
        year_adjustments = {
            item["sheet_row"]: item for item in prepared["year_adjustments"]
        }
        for row in rows:
            number_issue = number_adjustments.get(row["sheet_row"])
            year_issue = year_adjustments.get(row["sheet_row"])
            reasons = []
            if number_issue:
                reasons.append(number_issue["reason"])
            if year_issue:
                reasons.append(
                    f"Year {year_issue['source_year']}: {year_issue['reason']}"
                )
            if number_issue and year_issue:
                status = "Imported with number adjustment and year warning"
            elif number_issue:
                status = "Imported with number adjustment"
            elif year_issue:
                status = "Imported with year warning"
            else:
                status = "Imported"
            writer.writerow([
                status,
                row["sheet_row"],
                row.get("Code"),
                row["entry_number"],
                row.get("Name"),
                "; ".join(reasons),
            ])
        for item in prepared["skipped"]:
            writer.writerow([
                "Skipped",
                item["sheet_row"],
                item.get("source_code"),
                "",
                item.get("name"),
                item["reason"],
            ])
    state_file.unlink(missing_ok=True)
    return templates.TemplateResponse(
        request=request,
        name="spreadsheet_migration_result.html",
        context={
            "imported_count": len(entries),
            "skipped_count": prepared["skipped_count"],
            "adjustments": prepared["number_adjustments"],
            "year_adjustment_count": len(prepared["year_adjustments"]),
            "backup_name": backup_path.name,
            "report_name": report_name,
        },
    )


@router.get("/collection/migration/report/{filename}")
async def spreadsheet_migration_report(filename: str):
    if not re.fullmatch(r"spreadsheet-migration-report-[0-9]{8}-[0-9]{6}\.csv", filename):
        raise HTTPException(status_code=404, detail="Report not found")
    path = Path(get_settings().export_dir).resolve() / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Report not found")
    return FileResponse(path, filename=filename, media_type="text/csv")
