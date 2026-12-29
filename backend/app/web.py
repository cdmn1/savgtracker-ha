import re
import uuid
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.db.session import get_session
from app.models.collection import (
    AuditEvent,
    CollectionEntry,
    ContentStatus,
    EntryContent,
    RelationshipKind,
    TrackerStatus,
)
from app.models.taxonomy import ItemType, MediaFormat, Region, System
from app.services.artwork import cache_cover_image
from app.services.numbering import reserve_entry_number
from app.services.url_import import (
    ImportPageError,
    fetch_vgcollect_item,
    normalize_vgcollect_url,
)

BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))
settings = get_settings()
templates.env.globals["app_version"] = settings.app_version
router = APIRouter(tags=["web"])
VALID_CONDITIONS = ("Sealed", "Mint", "Very good", "Good", "Reasonable", "Poor", "Terrible")
ARTWORK_FILENAME_PATTERN = re.compile(r"[a-f0-9]{32}\.(?:jpg|png|webp|gif)")


def remove_cached_artwork(paths: list[str | None], keep: str | None = None) -> None:
    artwork_dir = Path(settings.artwork_dir)
    for filename in set(paths):
        if filename and filename != keep and ARTWORK_FILENAME_PATTERN.fullmatch(filename):
            (artwork_dir / filename).unlink(missing_ok=True)


def local_today() -> date:
    return datetime.now(ZoneInfo(settings.timezone)).date()


def months_ago(value: date, months: int) -> date:
    month_index = value.month - months
    year = value.year + (month_index - 1) // 12
    month = (month_index - 1) % 12 + 1
    day = min(value.day, monthrange(year, month)[1])
    return date(year, month, day)


def optional_text(value: object) -> str | None:
    text = str(value).strip() if value is not None else ""
    return text or None


def optional_uuid(value: object) -> uuid.UUID | None:
    text = optional_text(value)
    return uuid.UUID(text) if text else None


def optional_int(value: object) -> int | None:
    text = optional_text(value)
    return int(text) if text else None


def optional_decimal(value: object) -> Decimal | None:
    text = optional_text(value)
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise ValueError("Invalid purchase price") from exc


async def taxonomy_context(
    session: AsyncSession,
    include_inactive: bool = False,
) -> dict:
    region_query = select(Region).order_by(Region.sort_order, Region.name)
    system_query = select(System).order_by(System.sort_order, System.name)
    item_type_query = select(ItemType).order_by(ItemType.sort_order, ItemType.name)
    media_query = select(MediaFormat).order_by(MediaFormat.sort_order, MediaFormat.name)
    if not include_inactive:
        region_query = region_query.where(Region.is_active.is_(True))
        system_query = system_query.where(System.is_active.is_(True))
        item_type_query = item_type_query.where(ItemType.is_active.is_(True))
        media_query = media_query.where(MediaFormat.is_active.is_(True))
    regions = list((await session.scalars(region_query)).all())
    systems = list((await session.scalars(system_query)).all())
    item_types = list((await session.scalars(item_type_query)).all())
    media_formats = list((await session.scalars(media_query)).all())
    return {
        "regions": regions,
        "systems": systems,
        "item_types": item_types,
        "media_formats": media_formats,
    }


@router.get("/taxonomy")
async def taxonomy_page(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    regions = list((await session.scalars(
        select(Region).order_by(Region.sort_order, Region.name)
    )).all())
    systems = list((await session.scalars(
        select(System).order_by(System.sort_order, System.name)
    )).all())
    item_types = list((await session.scalars(
        select(ItemType).order_by(ItemType.sort_order, ItemType.name)
    )).all())
    media_formats = list((await session.scalars(
        select(MediaFormat).order_by(MediaFormat.sort_order, MediaFormat.name)
    )).all())
    return templates.TemplateResponse(
        request=request,
        name="taxonomy.html",
        context={
            "regions": regions,
            "systems": systems,
            "item_types": item_types,
            "media_formats": media_formats,
            "system_names": {item.id: item.name for item in systems},
            "region_names": {item.id: item.name for item in regions},
            "type_names": {item.id: item.name for item in item_types},
        },
    )


@router.post("/taxonomy/{kind}")
async def taxonomy_create(
    kind: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    form = await request.form()
    name = optional_text(form.get("name"))
    if not name:
        raise HTTPException(status_code=400, detail="A name is required")
    code = optional_text(form.get("code"))
    sort_order = optional_int(form.get("sort_order")) or 0

    if kind == "regions":
        if not code:
            raise HTTPException(status_code=400, detail="A region code is required")
        record = Region(code=code, name=name, sort_order=sort_order)
    elif kind == "systems":
        record = System(
            code=code,
            name=name,
            sort_order=sort_order,
            parent_id=optional_uuid(form.get("parent_id")),
            region_id=optional_uuid(form.get("region_id")),
        )
    elif kind == "media-formats":
        if not code:
            raise HTTPException(status_code=400, detail="A media format code is required")
        record = MediaFormat(code=code, name=name, sort_order=sort_order)
    elif kind == "types":
        if not code:
            raise HTTPException(status_code=400, detail="A type code is required")
        record = ItemType(
            code=code,
            name=name,
            sort_order=sort_order,
            parent_id=optional_uuid(form.get("parent_id")),
        )
    else:
        raise HTTPException(status_code=404, detail="Taxonomy category not found")

    session.add(record)
    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail="Taxonomy value conflicts with existing data",
        ) from exc
    return RedirectResponse("/taxonomy", status_code=303)


@router.post("/taxonomy/{kind}/{record_id}/update")
async def taxonomy_update(
    kind: str,
    record_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    models = {
        "regions": Region,
        "systems": System,
        "media-formats": MediaFormat,
        "types": ItemType,
    }
    model = models.get(kind)
    if model is None:
        raise HTTPException(status_code=404, detail="Taxonomy category not found")
    record = await session.get(model, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Taxonomy value not found")

    form = await request.form()
    name = optional_text(form.get("name"))
    if not name:
        raise HTTPException(status_code=400, detail="A name is required")
    record.name = name
    record.sort_order = optional_int(form.get("sort_order")) or 0
    record.is_active = form.get("is_active") == "on"

    if kind in {"regions", "media-formats", "types"}:
        code = optional_text(form.get("code"))
        if not code:
            raise HTTPException(status_code=400, detail="A code is required")
        record.code = code
    elif kind == "systems":
        record.code = optional_text(form.get("code"))
        record.parent_id = optional_uuid(form.get("parent_id"))
        record.region_id = optional_uuid(form.get("region_id"))
    if kind == "types":
        record.parent_id = optional_uuid(form.get("parent_id"))

    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail="Taxonomy change conflicts with existing data or hierarchy rules",
        ) from exc
    return RedirectResponse("/taxonomy", status_code=303)

@router.get("/")
async def home(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    total = await session.scalar(select(func.count()).select_from(CollectionEntry)) or 0
    recent = list((await session.scalars(
        select(CollectionEntry)
        .order_by(CollectionEntry.created_at.desc(), CollectionEntry.id.desc())
        .limit(6)
    )).all())

    contents_yes = await session.scalar(
        select(func.count()).select_from(EntryContent).where(
            EntryContent.status == ContentStatus.YES
        )
    ) or 0
    contents_no = await session.scalar(
        select(func.count()).select_from(EntryContent).where(
            EntryContent.status == ContentStatus.NO
        )
    ) or 0
    content_total = contents_yes + contents_no
    physical_completeness = (
        round(contents_yes * 100 / content_total, 1) if content_total else None
    )

    tracked_yes = await session.scalar(
        select(func.count()).select_from(CollectionEntry).where(
            CollectionEntry.pricecharting_status == TrackerStatus.YES
        )
    ) or 0
    tracked_no = await session.scalar(
        select(func.count()).select_from(CollectionEntry).where(
            CollectionEntry.pricecharting_status == TrackerStatus.NO
        )
    ) or 0
    tracking_total = tracked_yes + tracked_no
    tracking_coverage = (
        round(tracked_yes * 100 / tracking_total, 1) if tracking_total else None
    )

    today = local_today()
    never_audited = await session.scalar(
        select(func.count()).select_from(CollectionEntry).where(
            CollectionEntry.last_audited_at.is_(None)
        )
    ) or 0
    over_six_months = await session.scalar(
        select(func.count()).select_from(CollectionEntry).where(
            CollectionEntry.last_audited_at < months_ago(today, 6)
        )
    ) or 0

    catalogue_statement = text("""
        WITH RECURSIVE system_tree AS (
            SELECT id AS root_id, id AS descendant_id FROM systems
            UNION ALL
            SELECT tree.root_id, child.id
            FROM system_tree AS tree
            JOIN systems AS child ON child.parent_id = tree.descendant_id
        )
        SELECT
            tree.root_id AS system_id,
            root.name AS system_name,
            catalogue_release.region_id,
            region.name AS region_name,
            COUNT(DISTINCT catalogue_release.id) AS catalogue_total,
            COUNT(DISTINCT owned.catalogue_release_id) AS owned_total
        FROM system_tree AS tree
        JOIN catalogue_releases AS catalogue_release
            ON catalogue_release.system_id = tree.descendant_id
        JOIN systems AS root ON root.id = tree.root_id
        LEFT JOIN regions AS region ON region.id = catalogue_release.region_id
        LEFT JOIN collection_entries AS owned
            ON owned.catalogue_release_id = catalogue_release.id
            AND owned.system_id = catalogue_release.system_id
            AND owned.region_id IS NOT DISTINCT FROM catalogue_release.region_id
        GROUP BY tree.root_id, root.name, catalogue_release.region_id, region.name
        ORDER BY root.name, region.name NULLS FIRST
    """)
    catalogue_rows = [
        dict(row) for row in (await session.execute(catalogue_statement)).mappings()
    ]
    for row in catalogue_rows:
        row["missing_total"] = row["catalogue_total"] - row["owned_total"]
        row["coverage"] = round(
            row["owned_total"] * 100 / row["catalogue_total"], 1
        ) if row["catalogue_total"] else 0

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "entry_count": total,
            "recent_entries": recent,
            "physical_completeness": physical_completeness,
            "content_yes": contents_yes,
            "content_total": content_total,
            "tracking_coverage": tracking_coverage,
            "tracked_yes": tracked_yes,
            "tracking_total": tracking_total,
            "never_audited": never_audited,
            "over_six_months": over_six_months,
            "catalogue_rows": catalogue_rows,
        },
    )






@router.get("/stats")
async def statistics_dashboard(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    today = local_today()
    all_entries = list((await session.scalars(
        select(CollectionEntry).options(
            selectinload(CollectionEntry.item_type),
            selectinload(CollectionEntry.system),
            selectinload(CollectionEntry.region),
            selectinload(CollectionEntry.contents),
        )
    )).all())
    item_types = list((await session.scalars(select(ItemType))).all())
    systems = list((await session.scalars(select(System))).all())
    system_by_id = {item.id: item for item in systems}
    regions = list((await session.scalars(select(Region))).all())
    region_by_id = {item.id: item for item in regions}

    software_root_ids = {
        item.id for item in item_types
        if item.code.casefold() == "software" and item.parent_id is None
    }
    software_type_ids = software_root_ids | {
        item.id for item in item_types if item.parent_id in software_root_ids
    }

    def root_system(system_id: uuid.UUID | None) -> System | None:
        current = system_by_id.get(system_id) if system_id else None
        visited: set[uuid.UUID] = set()
        while current and current.parent_id and current.id not in visited:
            visited.add(current.id)
            current = system_by_id.get(current.parent_id)
        return current

    def root_system_name(system_id: uuid.UUID | None) -> str:
        root = root_system(system_id)
        return root.name if root else "Unassigned"

    games = [entry for entry in all_entries if entry.item_type_id in software_type_ids]

    month_start = today.replace(day=1)
    previous_month_start = months_ago(month_start, 1)
    year_start = date(today.year, 1, 1)
    previous_year_start = date(today.year - 1, 1, 1)
    period_ranges = [
        ("Current month", month_start, today + timedelta(days=1)),
        ("Previous month", previous_month_start, month_start),
        ("Current year", year_start, today + timedelta(days=1)),
        ("Previous year", previous_year_start, year_start),
    ]
    period_rows = []
    for label, start, end in period_ranges:
        selected = [
            entry for entry in games
            if entry.purchase_date is not None
            and start <= entry.purchase_date < end
        ]
        spent = sum(
            (entry.purchase_price for entry in selected if entry.purchase_price is not None),
            Decimal("0.00"),
        )
        period_rows.append({"label": label, "spent": spent, "acquired": len(selected)})

    current_year_priced_games = [
        entry for entry in games
        if entry.purchase_date is not None
        and year_start <= entry.purchase_date < today + timedelta(days=1)
        and entry.purchase_price is not None
    ]
    previous_year_priced_games = [
        entry for entry in games
        if entry.purchase_date is not None
        and previous_year_start <= entry.purchase_date < year_start
        and entry.purchase_price is not None
    ]
    current_year_average = (
        sum((entry.purchase_price for entry in current_year_priced_games), Decimal("0.00"))
        / len(current_year_priced_games)
        if current_year_priced_games else None
    )
    previous_year_average = (
        sum((entry.purchase_price for entry in previous_year_priced_games), Decimal("0.00"))
        / len(previous_year_priced_games)
        if previous_year_priced_games else None
    )
    average_spend_change_pct = (
        (current_year_average - previous_year_average)
        / previous_year_average * Decimal("100")
        if current_year_average is not None
        and previous_year_average is not None
        and previous_year_average != 0
        else None
    )

    system_counts: dict[tuple[uuid.UUID | None, str], int] = defaultdict(int)
    system_region_counts: dict[
        tuple[uuid.UUID | None, str, uuid.UUID | None, str], int
    ] = defaultdict(int)
    completeness: dict[tuple[uuid.UUID | None, str], dict[str, int]] = defaultdict(
        lambda: {
            "games": 0, "complete": 0, "missing_manual": 0,
            "missing_media": 0, "missing_box": 0, "not_assessed": 0,
        }
    )
    obi_completeness: dict[tuple[uuid.UUID | None, str], dict[str, int]] = defaultdict(
        lambda: {"obi_yes": 0, "obi_no": 0}
    )
    for entry in games:
        root = root_system(entry.system_id)
        system_id = root.id if root else None
        system_name = root.name if root else "Unassigned"
        system_region_id = (
            entry.region_id
            if entry.region_id is not None
            else (entry.system.region_id if entry.system else None)
        )
        system_region = region_by_id.get(system_region_id) if system_region_id else None
        region_name = system_region.name if system_region else "Unspecified"
        system_counts[(system_id, system_name)] += 1
        system_region_counts[(system_id, system_name, system_region_id, region_name)] += 1
        row = completeness[(system_id, system_name)]
        row["games"] += 1
        statuses = {
            content.component_key: content.status.value
            for content in entry.contents
        }
        obi_status = statuses.get("obi", "na")
        if obi_status in {"yes", "no"}:
            obi_row = obi_completeness[(system_id, system_name)]
            obi_row[f"obi_{obi_status}"] += 1
        for key in ("manual", "media", "box"):
            if statuses.get(key, "na") == "no":
                row[f"missing_{key}"] += 1
        required = [statuses.get(key, "na") for key in ("manual", "media", "box")]
        if all(status in {"yes", "na"} for status in required) and "yes" in required:
            row["complete"] += 1
        elif not any(status == "no" for status in required):
            row["not_assessed"] += 1

    system_rows = [
        {"system_id": system_id, "system_name": name, "games": count}
        for (system_id, name), count in sorted(
            system_counts.items(),
            key=lambda item: (-item[1], item[0][1].casefold()),
        )
    ]
    system_region_rows = [
        {
            "system_id": system_id, "system_name": system,
            "region_id": region_id, "region_name": region, "games": count,
        }
        for (system_id, system, region_id, region), count in sorted(
            system_region_counts.items(),
            key=lambda item: (item[0][1].casefold(), item[0][3].casefold()),
        )
    ]
    completeness_rows = [
        {"system_id": system_id, "system_name": name, **values}
        for (system_id, name), values in sorted(
            completeness.items(),
            key=lambda item: (-item[1]["games"], item[0][1].casefold()),
        )
    ]

    obi_completeness_rows = [
        {"system_id": system_id, "system_name": name, **values}
        for (system_id, name), values in sorted(
            obi_completeness.items(),
            key=lambda item: item[0][1].casefold(),
        )
    ]

    audit_cutoff = months_ago(today, 60)
    audit_never = sum(entry.last_audited_at is None for entry in all_entries)
    audit_recent = sum(
        entry.last_audited_at is not None and entry.last_audited_at >= audit_cutoff
        for entry in all_entries
    )
    audit_overdue = sum(
        entry.last_audited_at is not None and entry.last_audited_at < audit_cutoff
        for entry in all_entries
    )
    pricecharting_counts = {
        status.value: sum(entry.pricecharting_status == status for entry in all_entries)
        for status in TrackerStatus
    }

    return templates.TemplateResponse(
        request=request,
        name="stats.html",
        context={
            "current_year_average": current_year_average,
            "current_year_priced_count": len(current_year_priced_games),
            "previous_year_average": previous_year_average,
            "previous_year_priced_count": len(previous_year_priced_games),
            "average_spend_change_pct": average_spend_change_pct,
            "period_rows": period_rows,
            "game_count": len(games),
            "system_rows": system_rows,
            "system_region_rows": system_region_rows,
            "completeness_rows": completeness_rows,
            "obi_completeness_rows": obi_completeness_rows,
            "audit_never": audit_never,
            "audit_recent": audit_recent,
            "audit_overdue": audit_overdue,
            "pricecharting_yes": pricecharting_counts["yes"],
            "pricecharting_no": pricecharting_counts["no"],
            "pricecharting_na": pricecharting_counts["na"],
            "physical_item_count": len(all_entries),
        },
    )


@router.get("/audits")
async def audit_dashboard(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    today = local_today()
    total_items = await session.scalar(
        select(func.count()).select_from(CollectionEntry)
    ) or 0
    audited_today = await session.scalar(
        select(func.count()).select_from(CollectionEntry).where(
            CollectionEntry.last_audited_at == today
        )
    ) or 0
    never_audited = await session.scalar(
        select(func.count()).select_from(CollectionEntry).where(
            CollectionEntry.last_audited_at.is_(None)
        )
    ) or 0
    overdue = await session.scalar(
        select(func.count()).select_from(CollectionEntry).where(
            CollectionEntry.last_audited_at < months_ago(today, 6)
        )
    ) or 0
    recently_audited = list((await session.scalars(
        select(CollectionEntry)
        .options(
            selectinload(CollectionEntry.system),
            selectinload(CollectionEntry.region),
        )
        .where(CollectionEntry.last_audited_at.is_not(None))
        .order_by(CollectionEntry.last_audited_at.desc(), CollectionEntry.entry_number.asc())
        .limit(10)
    )).all())
    return templates.TemplateResponse(
        request=request,
        name="audits.html",
        context={
            "total_items": total_items,
            "audited_today": audited_today,
            "never_audited": never_audited,
            "overdue": overdue,
            "recently_audited": recently_audited,
        },
    )


@router.get("/audits/{entry_id}")
async def audit_entry_profile(
    request: Request,
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    entry = await session.scalar(
        select(CollectionEntry)
        .options(
            selectinload(CollectionEntry.system),
            selectinload(CollectionEntry.region),
            selectinload(CollectionEntry.audits),
            selectinload(CollectionEntry.contents),
        )
        .where(CollectionEntry.id == entry_id)
    )
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    source_asset = (await session.execute(
        text("""
            SELECT asset.local_path, asset.alt_text
            FROM entry_assets AS asset
            WHERE asset.collection_entry_id = :entry_id AND asset.asset_kind = 'cover'
            ORDER BY (asset.source_provider_id IS NULL) DESC, asset.sort_order, asset.created_at
            LIMIT 1
        """),
        {"entry_id": entry_id},
    )).mappings().first()
    return templates.TemplateResponse(
        request=request,
        name="audit_entry.html",
        context={
            "entry": entry,
            "source_asset": source_asset,
            "visible_contents": [
                content for content in entry.contents
                if content.status != ContentStatus.NA
            ],
        },
    )


@router.get("/collection")
async def collection_list(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    search = optional_text(request.query_params.get("q"))
    audit_filter = optional_text(request.query_params.get("audit")) or "all"
    source_filter = optional_text(request.query_params.get("source")) or "all"
    stat_filter = optional_text(request.query_params.get("stat")) or ""
    period_filter = optional_text(request.query_params.get("period")) or ""
    system_filter = optional_text(request.query_params.get("system")) or ""
    region_filter = optional_text(request.query_params.get("region")) or ""
    completeness_filter = optional_text(request.query_params.get("completeness")) or ""
    audit_stat_filter = optional_text(request.query_params.get("audit_status")) or ""
    tracking_filter = optional_text(request.query_params.get("tracking")) or ""

    statement = select(CollectionEntry).options(
        selectinload(CollectionEntry.item_type),
        selectinload(CollectionEntry.system),
        selectinload(CollectionEntry.region),
    ).order_by(CollectionEntry.entry_number.desc())
    if search:
        item_id_match = re.fullmatch(r"#\\s*(\\d+)", search)
        if search.startswith("#"):
            # A leading # switches the search to the unique numeric Item ID.
            # Invalid # queries deliberately return no results instead of
            # falling back to title/product-code matching.
            statement = statement.where(
                CollectionEntry.entry_number == int(item_id_match.group(1))
                if item_id_match
                else CollectionEntry.entry_number == -1
            )
        else:
            term = f"%{search}%"
            statement = statement.where(
                or_(
                    CollectionEntry.display_name.ilike(term),
                    CollectionEntry.friendly_name.ilike(term),
                    CollectionEntry.product_code.ilike(term),
                    CollectionEntry.barcode.ilike(term),
                )
            )
    if source_filter == "unlinked":
        statement = statement.where(text("""
            NOT EXISTS (
                SELECT 1 FROM entry_source_records es
                JOIN source_providers sp ON sp.id = es.source_provider_id
                WHERE es.collection_entry_id = collection_entries.id
                  AND sp.code = 'vgcollect'
            )
        """))
    elif source_filter == "linked":
        statement = statement.where(text("""
            EXISTS (
                SELECT 1 FROM entry_source_records es
                JOIN source_providers sp ON sp.id = es.source_provider_id
                WHERE es.collection_entry_id = collection_entries.id
                  AND sp.code = 'vgcollect'
            )
        """))

    today = local_today()
    if audit_filter == "never":
        statement = statement.where(CollectionEntry.last_audited_at.is_(None))
    elif audit_filter == "over_6_months":
        statement = statement.where(CollectionEntry.last_audited_at < months_ago(today, 6))
    elif audit_filter == "over_12_months":
        statement = statement.where(CollectionEntry.last_audited_at < months_ago(today, 12))
    elif audit_filter == "recent":
        statement = statement.where(CollectionEntry.last_audited_at >= months_ago(today, 6))

    if stat_filter in {
        "average_spend", "average_year", "period", "all_games", "system",
        "system_region", "completeness"
    }:
        item_types = list((await session.scalars(select(ItemType))).all())
        software_roots = {
            item.id for item in item_types
            if item.code.casefold() == "software" and item.parent_id is None
        }
        software_ids = software_roots | {
            item.id for item in item_types if item.parent_id in software_roots
        }
        statement = statement.where(CollectionEntry.item_type_id.in_(software_ids))

    if stat_filter == "average_spend":
        statement = statement.where(CollectionEntry.purchase_price.is_not(None))
    elif stat_filter == "average_year":
        average_year_ranges = {
            "current_year": (date(today.year, 1, 1), today + timedelta(days=1)),
            "previous_year": (date(today.year - 1, 1, 1), date(today.year, 1, 1)),
        }
        if period_filter in average_year_ranges:
            start_date, end_date = average_year_ranges[period_filter]
            statement = statement.where(
                CollectionEntry.purchase_date >= start_date,
                CollectionEntry.purchase_date < end_date,
                CollectionEntry.purchase_price.is_not(None),
            )
    elif stat_filter == "period":
        period_ranges = {
            "current_month": (today.replace(day=1), today + timedelta(days=1)),
            "previous_month": (months_ago(today.replace(day=1), 1), today.replace(day=1)),
            "current_year": (date(today.year, 1, 1), today + timedelta(days=1)),
            "previous_year": (date(today.year - 1, 1, 1), date(today.year, 1, 1)),
        }
        if period_filter in period_ranges:
            start_date, end_date = period_ranges[period_filter]
            statement = statement.where(
                CollectionEntry.purchase_date >= start_date,
                CollectionEntry.purchase_date < end_date,
            )

    if stat_filter in {"system", "system_region", "completeness"} and system_filter:
        all_systems = list((await session.scalars(select(System))).all())
        system_by_id = {item.id: item for item in all_systems}

        def root_id_for(item: System) -> uuid.UUID:
            current = item
            visited: set[uuid.UUID] = set()
            while current.parent_id and current.id not in visited:
                visited.add(current.id)
                parent = system_by_id.get(current.parent_id)
                if parent is None:
                    break
                current = parent
            return current.id

        if system_filter == "unassigned":
            statement = statement.where(CollectionEntry.system_id.is_(None))
        else:
            try:
                requested_root = uuid.UUID(system_filter)
            except ValueError:
                requested_root = None
            if requested_root:
                descendants = [
                    item.id for item in all_systems
                    if root_id_for(item) == requested_root
                ]
                statement = statement.where(CollectionEntry.system_id.in_(descendants))
            else:
                statement = statement.where(CollectionEntry.id.is_(None))

    if stat_filter == "system_region":
        if region_filter == "unspecified":
            statement = statement.where(
                CollectionEntry.region_id.is_(None),
                or_(
                    CollectionEntry.system_id.is_(None),
                    CollectionEntry.system.has(System.region_id.is_(None)),
                ),
            )
        elif region_filter:
            try:
                requested_region = uuid.UUID(region_filter)
            except ValueError:
                requested_region = None
            if requested_region:
                statement = statement.where(or_(
                    CollectionEntry.region_id == requested_region,
                    and_(
                        CollectionEntry.region_id.is_(None),
                        CollectionEntry.system.has(System.region_id == requested_region),
                    ),
                ))

    if stat_filter == "completeness" and completeness_filter:
        if completeness_filter in {"missing_manual", "missing_media", "missing_box"}:
            component_key = completeness_filter.removeprefix("missing_")
            statement = statement.where(text("""
                EXISTS (
                    SELECT 1 FROM entry_contents ec
                    WHERE ec.collection_entry_id = collection_entries.id
                      AND ec.component_key = :component_key
                      AND ec.status = 'no'
                )
            """).bindparams(component_key=component_key))
        elif completeness_filter == "complete":
            statement = statement.where(text("""
                EXISTS (
                    SELECT 1 FROM entry_contents ec
                    WHERE ec.collection_entry_id = collection_entries.id
                      AND ec.component_key IN ('manual', 'media', 'box')
                      AND ec.status = 'yes'
                )
                AND NOT EXISTS (
                    SELECT 1 FROM entry_contents ec
                    WHERE ec.collection_entry_id = collection_entries.id
                      AND ec.component_key IN ('manual', 'media', 'box')
                      AND ec.status = 'no'
                )
            """))
        elif completeness_filter == "not_assessed":
            statement = statement.where(text("""
                NOT EXISTS (
                    SELECT 1 FROM entry_contents ec
                    WHERE ec.collection_entry_id = collection_entries.id
                      AND ec.component_key IN ('manual', 'media', 'box')
                      AND ec.status IN ('yes', 'no')
                )
            """))
        elif completeness_filter == "obi_yes":
            statement = statement.where(text("""
                EXISTS (
                    SELECT 1 FROM entry_contents ec
                    WHERE ec.collection_entry_id = collection_entries.id
                      AND ec.component_key = 'obi'
                      AND ec.status = 'yes'
                )
            """))
        elif completeness_filter == "obi_no":
            statement = statement.where(text("""
                EXISTS (
                    SELECT 1 FROM entry_contents ec
                    WHERE ec.collection_entry_id = collection_entries.id
                      AND ec.component_key = 'obi'
                      AND ec.status = 'no'
                )
            """))
        elif completeness_filter == "obi_not_assessed":
            statement = statement.where(text("""
                NOT EXISTS (
                    SELECT 1 FROM entry_contents ec
                    WHERE ec.collection_entry_id = collection_entries.id
                      AND ec.component_key = 'obi'
                      AND ec.status IN ('yes', 'no')
                )
            """))

    if stat_filter == "audit":
        cutoff = months_ago(today, 60)
        if audit_stat_filter == "never":
            statement = statement.where(CollectionEntry.last_audited_at.is_(None))
        elif audit_stat_filter == "recent":
            statement = statement.where(CollectionEntry.last_audited_at >= cutoff)
        elif audit_stat_filter == "overdue":
            statement = statement.where(
                CollectionEntry.last_audited_at.is_not(None),
                CollectionEntry.last_audited_at < cutoff,
            )

    if stat_filter == "pricecharting" and tracking_filter in {"yes", "no", "na"}:
        statement = statement.where(
            CollectionEntry.pricecharting_status == TrackerStatus(tracking_filter)
        )

    stat_labels = {
        "average_spend": "Software games with a recorded purchase price",
        "average_year": {
            "current_year": "Software games acquired this year with a recorded purchase price",
            "previous_year": "Software games acquired last year with a recorded purchase price",
        }.get(period_filter, "Software games with a recorded purchase price in selected year"),
        "all_games": "All software games",
        "period": {
            "current_month": "Games acquired this month",
            "previous_month": "Games acquired last month",
            "current_year": "Games acquired this year",
            "previous_year": "Games acquired last year",
        }.get(period_filter, "Games acquired in selected period"),
        "system": "Games by system / platform",
        "system_region": "Games by system and region",
        "completeness": {
            "complete": "Complete games",
            "missing_manual": "Games missing manual",
            "missing_media": "Games missing media",
            "missing_box": "Games missing box",
            "not_assessed": "Games not yet assessed for completeness",
        }.get(completeness_filter, "Games by completeness"),
        "audit": {
            "never": "Physical items never audited",
            "recent": "Physical items audited within five years",
            "overdue": "Physical items overdue for audit",
        }.get(audit_stat_filter, "Physical items by audit status"),
        "pricecharting": {
            "yes": "Items tracked in PriceCharting",
            "no": "Items not tracked in PriceCharting",
            "na": "Items marked N/A for PriceCharting",
        }.get(tracking_filter, "Items by PriceCharting status"),
    }
    entries = list((await session.scalars(statement)).all())
    return templates.TemplateResponse(
        request=request,
        name="collection_list.html",
        context={
            "entries": entries,
            "search": search or "",
            "audit_filter": audit_filter,
            "source_filter": source_filter,
            "stat_filter": stat_filter,
            "stat_label": stat_labels.get(stat_filter, ""),
            "stat_params": {
                "stat": stat_filter, "period": period_filter, "system": system_filter,
                "region": region_filter, "completeness": completeness_filter,
                "audit_status": audit_stat_filter, "tracking": tracking_filter,
            },
        },
    )

async def find_barcode_matches(session: AsyncSession, barcode: str) -> list[CollectionEntry]:
    """Find all matching entries, normalizing punctuation and UPC-A/EAN-13 equivalents."""
    normalized = "".join(character for character in barcode if character.isdigit())
    if not normalized:
        return []
    equivalents = {normalized}
    if len(normalized) == 12:
        equivalents.add("0" + normalized)
    elif len(normalized) == 13 and normalized.startswith("0"):
        equivalents.add(normalized[1:])
    elif len(normalized) == 8 and normalized[0] in {"0", "1"}:
        number_system, x1, x2, x3, x4, x5, x6, check_digit = normalized
        if x6 in {"0", "1", "2"}:
            upc_a = number_system + x1 + x2 + x6 + "0000" + x3 + x4 + x5 + check_digit
        elif x6 == "3":
            upc_a = number_system + x1 + x2 + x3 + "00000" + x4 + x5 + check_digit
        elif x6 == "4":
            upc_a = number_system + x1 + x2 + x3 + x4 + "00000" + x5 + check_digit
        else:
            upc_a = number_system + x1 + x2 + x3 + x4 + x5 + "0000" + x6 + check_digit
        equivalents.add(upc_a)
        equivalents.add("0" + upc_a)
    statement = (
        select(CollectionEntry)
        .options(selectinload(CollectionEntry.system), selectinload(CollectionEntry.region))
        .where(func.regexp_replace(CollectionEntry.barcode, r"[^0-9]", "", "g").in_(equivalents))
        .order_by(CollectionEntry.entry_number.asc())
    )
    return list((await session.scalars(statement)).all())


@router.get("/collection/barcode-scan")
async def barcode_scan_page(request: Request, session: AsyncSession = Depends(get_session)):
    barcode = optional_text(request.query_params.get("barcode")) or ""
    normalized = "".join(character for character in barcode if character.isdigit())
    audit_mode = request.query_params.get("mode") == "audit"
    matches = await find_barcode_matches(session, normalized) if normalized else []
    if audit_mode and len(matches) == 1:
        return RedirectResponse(f"/audits/{matches[0].id}?source=barcode", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="barcode_scan.html",
        context={
            "barcode": normalized,
            "matches": matches,
            "audit_mode": audit_mode,
        },
    )


@router.get("/collection/barcode-search")
async def barcode_search(barcode: str, session: AsyncSession = Depends(get_session)):
    normalized = "".join(character for character in barcode if character.isdigit())
    if len(normalized) < 6 or len(normalized) > 14:
        raise HTTPException(status_code=400, detail="Enter a valid barcode")
    matches = await find_barcode_matches(session, normalized)
    return {
        "barcode": normalized,
        "matches": [
            {
                "id": str(entry.id),
                "entry_number": entry.entry_number,
                "display_name": entry.display_name,
                "friendly_name": entry.friendly_name,
                "system": entry.system.name if entry.system else None,
                "region": entry.region.name if entry.region else None,
                "barcode": entry.barcode,
            }
            for entry in matches
        ],
    }

@router.get("/collection/new")
async def collection_new(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    context = await taxonomy_context(session)
    suggested_number = await reserve_entry_number(session)
    barcode_value = optional_text(request.query_params.get("barcode")) or ""
    return templates.TemplateResponse(
        request=request,
        name="collection_new.html",
        context=context | {
            "error": None,
            "suggested_number": suggested_number,
            "barcode_value": barcode_value,
        },
    )


@router.post("/collection")
async def collection_create(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    form = await request.form()
    try:
        display_name = optional_text(form.get("display_name"))
        item_type_id = optional_uuid(form.get("item_type_id"))
        if not display_name:
            raise ValueError("Main display name is required")
        if item_type_id is None:
            raise ValueError("Choose an item type")
        purchase_date_text = optional_text(form.get("purchase_date"))
        condition = optional_text(form.get("condition"))
        if condition and condition not in VALID_CONDITIONS:
            raise ValueError("Choose a valid item condition")
        record = CollectionEntry(
            entry_number=await reserve_entry_number(
                session, optional_int(form.get("entry_number"))
            ),
            condition=condition,
            display_name=display_name,
            friendly_name=optional_text(form.get("friendly_name")),
            item_type_id=item_type_id,
            system_id=optional_uuid(form.get("system_id")),
            region_id=optional_uuid(form.get("region_id")),
            product_code=optional_text(form.get("product_code")),
            barcode=optional_text(form.get("barcode")),
            release_year=optional_int(form.get("release_year")),
            publisher=optional_text(form.get("publisher")),
            genre=optional_text(form.get("genre")),
            description=optional_text(form.get("description")),
            condition_notes=optional_text(form.get("condition_notes")),
            purchase_price=optional_decimal(form.get("purchase_price")),
            purchase_currency=(
                "EUR" if optional_decimal(form.get("purchase_price")) is not None else None
            ),
            purchase_date=(
                date.fromisoformat(purchase_date_text) if purchase_date_text else None
            ),
            vendor=optional_text(form.get("vendor")),
            vendor_comments=optional_text(form.get("vendor_comments")),
            comments=optional_text(form.get("comments")),
            pricecharting_status=TrackerStatus(str(form.get("pricecharting_status", "na"))),
            pricecharting_url=optional_text(form.get("pricecharting_url")),
        )
        media_format_id = optional_uuid(form.get("media_format_id"))
        if media_format_id:
            media_format = await session.scalar(
                select(MediaFormat).where(
                    MediaFormat.id == media_format_id,
                    MediaFormat.is_active.is_(True),
                )
            )
            if media_format is None:
                raise ValueError("Choose an active media format")
            record.media_formats = [media_format]
        session.add(record)
        await session.commit()
        return RedirectResponse(f"/collection/{record.id}", status_code=303)
    except (ValueError, SQLAlchemyError) as exc:
        await session.rollback()
        context = await taxonomy_context(session)
        return templates.TemplateResponse(
            request=request,
            name="collection_new.html",
            context=context | {
                "error": str(exc),
                "suggested_number": await reserve_entry_number(session),
            },
            status_code=400,
        )



@router.get("/collection/import")
async def collection_import_page(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    provider_enabled = await session.scalar(
        text("SELECT is_enabled FROM source_providers WHERE code = 'vgcollect'")
    )
    return templates.TemplateResponse(
        request=request,
        name="collection_import.html",
        context={
            "error": None if provider_enabled else (
                "VGCollect link import is disabled in provider configuration. "
                "Manual entry remains available."
            ),
            "provider_enabled": bool(provider_enabled),
        },
    )


@router.post("/collection/import/preview")
async def collection_import_preview(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    form = await request.form()
    source_url = optional_text(form.get("source_url")) or ""
    provider_enabled = await session.scalar(
        text("SELECT is_enabled FROM source_providers WHERE code = 'vgcollect'")
    )
    if not provider_enabled:
        return templates.TemplateResponse(
            request=request,
            name="collection_import.html",
            context={
                "error": (
                    "VGCollect link import is disabled in provider configuration. "
                    "You can add this item manually in the meantime."
                ),
                "source_url": source_url,
                "provider_enabled": False,
            },
            status_code=403,
        )
    try:
        preview = await fetch_vgcollect_item(source_url)
    except ImportPageError as exc:
        return templates.TemplateResponse(
            request=request,
            name="collection_import.html",
            context={
                "error": str(exc),
                "source_url": source_url,
                "provider_enabled": True,
            },
            status_code=400,
        )
    context = await taxonomy_context(session)
    suggested_region = next(
        (region for region in context["regions"] if region.code == preview.get("region_code")),
        None,
    )
    system_name = (preview.get("system_name") or "").casefold()
    def normalize_name(value: str) -> str:
        return "".join(char for char in value.casefold() if char.isalnum())
    normalized_hint = normalize_name(system_name)
    system_matches = [
        system for system in context["systems"]
        if normalized_hint and normalize_name(system.name).startswith(normalized_hint)
    ]
    suggested_system = next(
        (
            system for system in system_matches
            if suggested_region and system.region_id == suggested_region.id
        ),
        system_matches[0] if system_matches else None,
    )
    return templates.TemplateResponse(
        request=request,
        name="collection_import_preview.html",
        context=context | {
            "preview": preview,
            "error": None,
            "suggested_system_id": suggested_system.id if suggested_system else None,
            "suggested_region_id": suggested_region.id if suggested_region else None,
            "suggested_number": await reserve_entry_number(session),
        },
    )


@router.post("/collection/import/confirm")
async def collection_import_confirm(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    form = await request.form()
    provider_enabled = await session.scalar(
        text("SELECT is_enabled FROM source_providers WHERE code = 'vgcollect'")
    )
    if not provider_enabled:
        raise HTTPException(
            status_code=403,
            detail="VGCollect link import is disabled in provider configuration",
        )
    try:
        source_url, source_record_key = normalize_vgcollect_url(
            optional_text(form.get("source_url")) or ""
        )
        display_name = optional_text(form.get("display_name"))
        item_type_id = optional_uuid(form.get("item_type_id"))
        if not display_name:
            raise ValueError("Main display name is required")
        if item_type_id is None:
            raise ValueError("Choose an item type")

        item_type = await session.scalar(
            select(ItemType).where(ItemType.id == item_type_id, ItemType.is_active.is_(True))
        )
        if item_type is None:
            raise ValueError("Choose an active item type")

        system_id = optional_uuid(form.get("system_id"))
        region_id = optional_uuid(form.get("region_id"))
        if system_id and await session.get(System, system_id) is None:
            raise ValueError("The selected system no longer exists")
        if region_id and await session.get(Region, region_id) is None:
            raise ValueError("The selected region no longer exists")

        release_year = optional_int(form.get("release_year"))
        if release_year is not None and not 1950 <= release_year <= 2200:
            raise ValueError("Release year must be between 1950 and 2200")

        condition = optional_text(form.get("condition"))
        if condition and condition not in VALID_CONDITIONS:
            raise ValueError("Choose a valid item condition")
        record = CollectionEntry(
            entry_number=await reserve_entry_number(
                session,
                optional_int(form.get("entry_number")),
            ),
            condition=condition,
            display_name=display_name,
            item_type_id=item_type_id,
            system_id=system_id,
            region_id=region_id,
            release_year=release_year,
            product_code=optional_text(form.get("product_code")),
            barcode=optional_text(form.get("barcode")),
            publisher=optional_text(form.get("publisher")),
            genre=optional_text(form.get("genre")),
            description=optional_text(form.get("description")),
        )
        media_format_id = optional_uuid(form.get("media_format_id"))
        if media_format_id:
            media_format = await session.scalar(
                select(MediaFormat).where(
                    MediaFormat.id == media_format_id,
                    MediaFormat.is_active.is_(True),
                )
            )
            if media_format is None:
                raise ValueError("Choose an active media format")
            record.media_formats = [media_format]

        provider_id = await session.scalar(
            text("SELECT id FROM source_providers WHERE code = 'vgcollect'")
        )
        if provider_id is None:
            raise ValueError("VGCollect source registration is missing; no item was saved")

        session.add(record)
        await session.flush()
        await session.execute(
            text("""
                INSERT INTO entry_source_records (
                    collection_entry_id, source_provider_id, record_kind,
                    source_url, source_record_key, imported_at
                ) VALUES (
                    :entry_id, :provider_id, 'collection_import',
                    :source_url, :record_key, now()
                )
                ON CONFLICT (collection_entry_id, source_provider_id, source_url)
                DO NOTHING
            """),
            {
                "entry_id": record.id,
                "provider_id": provider_id,
                "source_url": source_url,
                "record_key": source_record_key,
            },
        )

        image_url = optional_text(form.get("image_url"))
        if image_url:
            parsed_image = urlsplit(image_url)
            if (
                parsed_image.scheme.lower() == "https"
                and parsed_image.hostname
                and not parsed_image.username
                and not parsed_image.password
            ):
                local_artwork = None
                try:
                    local_artwork = await cache_cover_image(image_url)
                except (httpx.HTTPError, ValueError, OSError):
                    # Cover artwork is optional: an unavailable external image host
                    # must never prevent the collection entry from being saved.
                    local_artwork = None
                await session.execute(
                    text("""
                        INSERT INTO entry_assets (
                            collection_entry_id, asset_kind, url, local_path, alt_text,
                            source_provider_id, sort_order
                        ) VALUES (
                            :entry_id, 'cover', :image_url, :local_path, :alt_text,
                            :provider_id, 0
                        )
                    """),
                    {
                        "entry_id": record.id,
                        "image_url": image_url,
                        "local_path": local_artwork,
                        "alt_text": f"Artwork for {display_name}",
                        "provider_id": provider_id,
                    },
                )

        await session.commit()
        return RedirectResponse(f"/collection/{record.id}", status_code=303)
    except (ValueError, SQLAlchemyError) as exc:
        await session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc




@router.post("/collection/{entry_id}/link-vgcollect/preview")
async def collection_link_vgcollect_preview(
    request: Request,
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    entry = await session.get(CollectionEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    provider_enabled = await session.scalar(
        text("SELECT is_enabled FROM source_providers WHERE code = 'vgcollect'")
    )
    if not provider_enabled:
        raise HTTPException(
            status_code=403,
            detail="VGCollect link import is disabled in provider configuration",
        )
    form = await request.form()
    replace_existing = form.get("replace_existing") == "on"
    existing_source = await session.scalar(text("""
        SELECT source_url FROM entry_source_records
        WHERE collection_entry_id = :entry_id
          AND source_provider_id = (SELECT id FROM source_providers WHERE code = 'vgcollect')
        LIMIT 1
    """), {"entry_id": entry_id})
    if existing_source and not replace_existing:
        raise HTTPException(status_code=409, detail="This item is already linked to VGCollect")
    try:
        source_url, _ = normalize_vgcollect_url(
            optional_text(form.get("source_url")) or ""
        )
        preview = await fetch_vgcollect_item(source_url)
    except ImportPageError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return templates.TemplateResponse(
        request=request,
        name="collection_link_preview.html",
        context={
            "entry": entry,
            "preview": preview,
            "error": None,
            "replace_existing": replace_existing,
        },
    )


@router.post("/collection/{entry_id}/link-vgcollect/confirm")
async def collection_link_vgcollect_confirm(
    request: Request,
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    entry = await session.get(CollectionEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    form = await request.form()
    if form.get("confirm_exact_release") != "on":
        raise HTTPException(
            status_code=400,
            detail="Confirm that the VGCollect page is the exact release before linking",
        )
    provider_enabled = await session.scalar(
        text("SELECT is_enabled FROM source_providers WHERE code = 'vgcollect'")
    )
    if not provider_enabled:
        raise HTTPException(
            status_code=403,
            detail="VGCollect link import is disabled in provider configuration",
        )
    try:
        source_url, source_record_key = normalize_vgcollect_url(
            optional_text(form.get("source_url")) or ""
        )
    except ImportPageError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    provider_id = await session.scalar(
        text("SELECT id FROM source_providers WHERE code = 'vgcollect'")
    )
    if provider_id is None:
        raise HTTPException(status_code=409, detail="VGCollect source registration is missing")
    replace_existing = form.get("replace_existing") == "on"
    current_source = await session.scalar(text("""
        SELECT source_url FROM entry_source_records
        WHERE collection_entry_id = :entry_id AND source_provider_id = :provider_id
        ORDER BY created_at LIMIT 1
    """), {"entry_id": entry_id, "provider_id": provider_id})
    if current_source and not replace_existing:
        raise HTTPException(status_code=409, detail="This item is already linked to VGCollect")
    if replace_existing and not current_source:
        raise HTTPException(
            status_code=409,
            detail="There is no existing VGCollect link to replace",
        )
    already_linked = await session.scalar(text("""
        SELECT collection_entry_id FROM entry_source_records
        WHERE source_provider_id = :provider_id AND source_url = :source_url
        LIMIT 1
    """), {"provider_id": provider_id, "source_url": source_url})
    if already_linked is not None and already_linked != entry_id:
        raise HTTPException(
            status_code=409,
            detail="This VGCollect release is already linked to another collection item",
        )
    if already_linked == entry_id:
        return await collection_refresh_vgcollect_preview(request, entry_id, session)
    if replace_existing:
        await session.execute(text("""
            DELETE FROM entry_source_records
            WHERE collection_entry_id = :entry_id
              AND source_provider_id = :provider_id
        """), {"entry_id": entry_id, "provider_id": provider_id})
    await session.execute(text("""
        INSERT INTO entry_source_records (
            collection_entry_id, source_provider_id, record_kind,
            source_url, source_record_key, imported_at
        ) VALUES (
            :entry_id, :provider_id, 'collection_import',
            :source_url, :record_key, now()
        )
        ON CONFLICT (collection_entry_id, source_provider_id, source_url)
        DO NOTHING
    """), {
        "entry_id": entry_id,
        "provider_id": provider_id,
        "source_url": source_url,
        "record_key": source_record_key,
    })
    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Could not link VGCollect source") from exc
    return await collection_refresh_vgcollect_preview(request, entry_id, session)


@router.post("/collection/{entry_id}/unlink-vgcollect")
async def collection_unlink_vgcollect(
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    entry = await session.get(CollectionEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    await session.execute(text("""
        DELETE FROM entry_source_records
        WHERE collection_entry_id = :entry_id
          AND source_provider_id = (SELECT id FROM source_providers WHERE code = 'vgcollect')
    """), {"entry_id": entry_id})
    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Could not remove VGCollect link") from exc
    return RedirectResponse(f"/collection/{entry_id}", status_code=303)


@router.get("/collection/{entry_id}")
async def collection_detail(
    request: Request,
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    statement = select(CollectionEntry).options(
        selectinload(CollectionEntry.contents),
        selectinload(CollectionEntry.media_formats),
        selectinload(CollectionEntry.item_type),
        selectinload(CollectionEntry.system),
        selectinload(CollectionEntry.region),
        selectinload(CollectionEntry.related_entry),
        selectinload(CollectionEntry.related_entries),
        selectinload(CollectionEntry.audits),
    ).where(CollectionEntry.id == entry_id)
    entry = await session.scalar(statement)
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    visible_contents = [
        content for content in entry.contents if content.status != ContentStatus.NA
    ]
    source_records = list((await session.execute(
        text("""
            SELECT provider.name AS provider_name, source.source_url
            FROM entry_source_records AS source
            JOIN source_providers AS provider ON provider.id = source.source_provider_id
            WHERE source.collection_entry_id = :entry_id
            ORDER BY source.created_at
        """), {"entry_id": entry_id}
    )).mappings())
    source_assets = list((await session.execute(
        text("""
            SELECT asset.id, asset.url, asset.local_path, asset.alt_text,
                   asset.source_provider_id
            FROM entry_assets AS asset
            WHERE asset.collection_entry_id = :entry_id AND asset.asset_kind = 'cover'
            ORDER BY CASE WHEN asset.source_provider_id IS NULL THEN 0 ELSE 1 END,
                     asset.sort_order, asset.created_at
            LIMIT 1
        """), {"entry_id": entry_id}
    )).mappings())
    taxonomy = await taxonomy_context(session, include_inactive=True)
    related_entries = list((await session.scalars(
        select(CollectionEntry)
        .where(
            CollectionEntry.related_entry_id.is_(None),
            CollectionEntry.id != entry_id,
        )
        .order_by(CollectionEntry.entry_number.desc())
    )).all())
    return templates.TemplateResponse(
        request=request,
        name="collection_detail.html",
        context={
            "entry": entry,
            "visible_contents": visible_contents,
            "content_fields": entry.contents,
            "statuses": list(ContentStatus),
            "relationship_kinds": list(RelationshipKind),
            "related_entries": related_entries,
            "source_records": source_records,
            "source_assets": source_assets,
        } | taxonomy,
    )


@router.post("/collection/{entry_id}/details")
async def collection_update_details(
    request: Request,
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    entry = await session.scalar(
        select(CollectionEntry)
        .options(selectinload(CollectionEntry.media_formats))
        .where(CollectionEntry.id == entry_id)
    )
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    form = await request.form()
    display_name = optional_text(form.get("display_name"))
    item_type_id = optional_uuid(form.get("item_type_id"))
    if not display_name or item_type_id is None:
        raise HTTPException(status_code=400, detail="Display name and type are required")

    related_entry_id = optional_uuid(form.get("related_entry_id"))
    relationship_kind = optional_text(form.get("relationship_kind"))
    if related_entry_id and not relationship_kind:
        raise HTTPException(
            status_code=400,
            detail="Choose duplicate, variant, or bundle for the relationship",
        )

    try:
        entry.entry_number = await reserve_entry_number(
            session,
            optional_int(form.get("entry_number")),
            exclude_id=entry.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    condition = optional_text(form.get("condition"))
    if condition and condition not in VALID_CONDITIONS:
        raise HTTPException(
            status_code=400,
            detail="Choose a valid item condition",
        )
    entry.condition = condition
    entry.display_name = display_name
    entry.friendly_name = optional_text(form.get("friendly_name"))
    entry.item_type_id = item_type_id
    entry.system_id = optional_uuid(form.get("system_id"))
    entry.region_id = optional_uuid(form.get("region_id"))
    entry.product_code = optional_text(form.get("product_code"))
    entry.barcode = optional_text(form.get("barcode"))
    entry.release_year = optional_int(form.get("release_year"))
    entry.publisher = optional_text(form.get("publisher"))
    entry.genre = optional_text(form.get("genre"))
    entry.description = optional_text(form.get("description"))
    entry.condition_notes = optional_text(form.get("condition_notes"))
    entry.purchase_price = optional_decimal(form.get("purchase_price"))
    entry.purchase_currency = "EUR" if entry.purchase_price is not None else None
    purchase_date_text = optional_text(form.get("purchase_date"))
    entry.purchase_date = date.fromisoformat(purchase_date_text) if purchase_date_text else None
    entry.vendor = optional_text(form.get("vendor"))
    entry.vendor_comments = optional_text(form.get("vendor_comments"))
    entry.comments = optional_text(form.get("comments"))
    entry.related_entry_id = related_entry_id
    entry.relationship_kind = RelationshipKind(relationship_kind) if related_entry_id else None

    selected_media_id = optional_text(form.get("media_format_id"))
    if selected_media_id != "__keep__":
        media_format_id = optional_uuid(selected_media_id)
        if media_format_id:
            media_format = await session.get(MediaFormat, media_format_id)
            if media_format is None:
                raise HTTPException(
                    status_code=400,
                    detail="Selected media format no longer exists",
                )
            entry.media_formats = [media_format]
        else:
            entry.media_formats = []

    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail="Could not save item details or relationship",
        ) from exc
    return RedirectResponse(f"/collection/{entry_id}", status_code=303)


@router.post("/collection/{entry_id}/delete")
async def collection_delete(
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    entry = await session.get(CollectionEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")

    linked_count = await session.scalar(
        select(func.count()).select_from(CollectionEntry).where(
            CollectionEntry.related_entry_id == entry_id
        )
    ) or 0
    if linked_count:
        raise HTTPException(
            status_code=409,
            detail=(
                "This item has linked copies or variants. Unlink or reassign "
                "those entries before deleting the main item."
            ),
        )

    await session.delete(entry)
    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail="This entry is still referenced by other collection data and cannot be deleted.",
        ) from exc
    return RedirectResponse("/collection", status_code=303)



@router.post("/collection/{entry_id}/audit")
async def collection_audit(
    request: Request,
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    entry = await session.get(CollectionEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    form = await request.form()
    entry.last_audited_at = local_today()
    session.add(
        AuditEvent(
            collection_entry_id=entry_id,
            notes=optional_text(form.get("notes")),
        )
    )
    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Could not record item audit") from exc
    if form.get("return_to") == "audits":
        destination = f"/audits/{entry_id}"
    else:
        destination = f"/collection/{entry_id}"
    return RedirectResponse(destination, status_code=303)


@router.post("/collection/{entry_id}/contents")
async def collection_update_contents(
    request: Request,
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    entry = await session.scalar(
        select(CollectionEntry).options(selectinload(CollectionEntry.contents))
        .where(CollectionEntry.id == entry_id)
    )
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    form = await request.form()
    for content in entry.contents:
        raw_status = optional_text(form.get(content.component_key)) or "na"
        content.status = ContentStatus(raw_status)
        description_key = f"{content.component_key}_description"
        if description_key in form:
            content.description = optional_text(form.get(description_key))
    try:
        await session.commit()
    except SQLAlchemyError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Could not update physical contents")
    return RedirectResponse(f"/collection/{entry_id}", status_code=303)


@router.post("/collection/{entry_id}/tracking")
async def collection_update_tracking(
    request: Request,
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    entry = await session.get(CollectionEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    form = await request.form()
    entry.pricecharting_status = TrackerStatus(str(form.get("pricecharting_status", "na")))
    if entry.pricecharting_status == TrackerStatus.YES:
        entry.pricecharting_url = optional_text(form.get("pricecharting_url"))
    try:
        await session.commit()
    except SQLAlchemyError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Could not update PriceCharting tracking")
    return RedirectResponse(f"/collection/{entry_id}", status_code=303)


@router.get("/artwork/{filename}")
async def cached_artwork(filename: str):
    import re
    if not re.fullmatch(r"[a-f0-9]{32}\.(?:jpg|png|webp|gif)", filename):
        raise HTTPException(status_code=404, detail="Artwork not found")
    path = Path(settings.artwork_dir) / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Artwork not found")
    return FileResponse(path)


@router.post("/collection/{entry_id}/artwork/upload")
async def collection_upload_artwork(
    entry_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    entry = await session.get(CollectionEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")

    upload = (await request.form()).get("artwork")
    if not upload or not getattr(upload, "filename", None) or not hasattr(upload, "read"):
        raise HTTPException(status_code=400, detail="Choose an image to upload")

    image_data = await upload.read(8 * 1024 * 1024 + 1)
    if not image_data:
        raise HTTPException(status_code=400, detail="The selected image is empty")
    if len(image_data) > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Artwork image exceeds the 8 MB limit")

    signatures = (
        (bytes.fromhex("ffd8ff"), ".jpg"),
        (bytes.fromhex("89504e470d0a1a0a"), ".png"),
        (b"GIF87a", ".gif"),
        (b"GIF89a", ".gif"),
    )
    extension = next(
        (suffix for signature, suffix in signatures if image_data.startswith(signature)),
        None,
    )
    if (
        extension is None
        and len(image_data) >= 12
        and image_data[:4] == b"RIFF"
        and image_data[8:12] == b"WEBP"
    ):
        extension = ".webp"
    if extension is None:
        raise HTTPException(
            status_code=400,
            detail="Unsupported image. Use JPEG, PNG, WebP or GIF.",
        )

    artwork_dir = Path(settings.artwork_dir)
    artwork_dir.mkdir(parents=True, exist_ok=True)
    filename = uuid.uuid4().hex + extension
    destination = artwork_dir / filename
    destination.write_bytes(image_data)

    existing_assets = list((await session.execute(text("""
        SELECT id, local_path
        FROM entry_assets
        WHERE collection_entry_id = :entry_id AND asset_kind = 'cover'
    """), {"entry_id": entry_id})).mappings())
    old_paths = [asset["local_path"] for asset in existing_assets]

    try:
        # A collection item has one active cover, regardless of its source.
        await session.execute(text("""
            DELETE FROM entry_assets
            WHERE collection_entry_id = :entry_id AND asset_kind = 'cover'
        """), {"entry_id": entry_id})
        await session.execute(text("""
            INSERT INTO entry_assets (
                collection_entry_id, asset_kind, url, local_path,
                alt_text, source_provider_id, sort_order
            ) VALUES (
                :entry_id, 'cover', :url, :local_path, :alt_text, NULL, -1
            )
        """), {
            "entry_id": entry_id,
            "url": "manual-upload://" + filename,
            "local_path": filename,
            "alt_text": "Manually uploaded artwork for " + entry.display_name,
        })
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        destination.unlink(missing_ok=True)
        raise HTTPException(
            status_code=409,
            detail="Could not save uploaded artwork",
        ) from exc

    remove_cached_artwork(old_paths, keep=filename)
    return RedirectResponse("/collection/" + str(entry_id), status_code=303)


@router.post("/collection/{entry_id}/artwork/remove")
async def collection_remove_artwork(
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    if await session.get(CollectionEntry, entry_id) is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")

    assets = list((await session.execute(text("""
        SELECT id, local_path
        FROM entry_assets
        WHERE collection_entry_id = :entry_id AND asset_kind = 'cover'
    """), {"entry_id": entry_id})).mappings())
    if assets:
        await session.execute(text("""
            DELETE FROM entry_assets
            WHERE collection_entry_id = :entry_id AND asset_kind = 'cover'
        """), {"entry_id": entry_id})
        try:
            await session.commit()
        except SQLAlchemyError as exc:
            await session.rollback()
            raise HTTPException(
                status_code=409,
                detail="Could not remove artwork",
            ) from exc
        remove_cached_artwork([asset["local_path"] for asset in assets])
    return RedirectResponse("/collection/" + str(entry_id), status_code=303)


@router.post("/collection/{entry_id}/refresh-vgcollect/preview")
async def collection_refresh_vgcollect_preview(
    request: Request,
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    entry = await session.scalar(
        select(CollectionEntry).options(
            selectinload(CollectionEntry.system),
            selectinload(CollectionEntry.region),
        ).where(CollectionEntry.id == entry_id)
    )
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    source_url = await session.scalar(text("""
        SELECT source_url FROM entry_source_records
        WHERE collection_entry_id = :entry_id
          AND source_provider_id = (SELECT id FROM source_providers WHERE code = 'vgcollect')
        ORDER BY created_at LIMIT 1
    """), {"entry_id": entry_id})
    if not source_url:
        raise HTTPException(
            status_code=404,
            detail="No saved VGCollect source reference exists",
        )
    try:
        preview = await fetch_vgcollect_item(source_url)
    except ImportPageError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    context = await taxonomy_context(session, include_inactive=True)
    region = next(
        (item for item in context["regions"] if item.code == preview.get("region_code")),
        None,
    )
    hint = "".join(ch for ch in (preview.get("system_name") or "").casefold() if ch.isalnum())
    systems = [
        item
        for item in context["systems"]
        if hint
        and "".join(
            ch for ch in item.name.casefold() if ch.isalnum()
        ).startswith(hint)
    ]
    system = next(
        (item for item in systems if region and item.region_id == region.id),
        systems[0] if systems else None,
    )
    fields = [
        ("display_name", "Display name"), ("description", "Description"),
        ("release_year", "Release year"), ("product_code", "Product code"),
        ("barcode", "Barcode"), ("publisher", "Publisher"),
        ("genre", "Genre"),
    ]
    current = {key: getattr(entry, key) for key, _ in fields}
    return templates.TemplateResponse(
        request=request,
        name="collection_refresh_preview.html",
        context=context | {
            "entry": entry,
            "preview": preview,
            "current": current,
            "fields": fields,
            "suggested_system_id": system.id if system else None,
            "suggested_region_id": region.id if region else None,
            "error": None,
        },
    )


@router.post("/collection/{entry_id}/refresh-vgcollect/apply")
async def collection_refresh_vgcollect_apply(
    request: Request,
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    entry = await session.get(CollectionEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    form = await request.form()
    source_url, _ = normalize_vgcollect_url(optional_text(form.get("source_url")) or "")
    saved_url = await session.scalar(text("""
        SELECT source_url FROM entry_source_records
        WHERE collection_entry_id = :entry_id
          AND source_provider_id = (SELECT id FROM source_providers WHERE code = 'vgcollect')
        ORDER BY created_at LIMIT 1
    """), {"entry_id": entry_id})
    if saved_url != source_url:
        raise HTTPException(
            status_code=400,
            detail="The submitted source does not match this item's saved VGCollect reference",
        )
    refresh_fields = (
        "display_name", "description", "release_year", "product_code",
        "barcode", "publisher", "genre",
    )
    for key in refresh_fields:
        if form.get(f"apply_{key}") == "on":
            value = optional_text(form.get(key))
            if key == "release_year":
                year = optional_int(value)
                if year is not None and not 1950 <= year <= 2200:
                    raise HTTPException(
                        status_code=400,
                        detail="Release year must be between 1950 and 2200",
                    )
                setattr(entry, key, year)
            elif value:
                setattr(entry, key, value)
    if form.get("apply_system") == "on":
        entry.system_id = optional_uuid(form.get("system_id"))
    if form.get("apply_region") == "on":
        entry.region_id = optional_uuid(form.get("region_id"))
    old_artwork_path = None
    new_artwork_path = None
    if form.get("apply_image") == "on":
        image_url = optional_text(form.get("image_url"))
        manual_artwork_exists = await session.scalar(text("""
            SELECT EXISTS (
                SELECT 1 FROM entry_assets
                WHERE collection_entry_id = :entry_id
                  AND asset_kind = 'cover'
                  AND source_provider_id IS NULL
            )
        """), {"entry_id": entry_id})
        # A manually selected cover remains authoritative during metadata refresh.
        if image_url and not manual_artwork_exists:
            try:
                local_artwork = await cache_cover_image(image_url)
            except (ValueError, OSError):
                local_artwork = None
            if local_artwork:
                new_artwork_path = local_artwork
                provider_id = await session.scalar(
                    text("SELECT id FROM source_providers WHERE code = 'vgcollect'")
                )
                existing_asset = (await session.execute(text("""
                    SELECT id, local_path FROM entry_assets
                    WHERE collection_entry_id = :entry_id AND asset_kind = 'cover'
                      AND source_provider_id = :provider_id
                    ORDER BY sort_order LIMIT 1
                """), {"entry_id": entry_id, "provider_id": provider_id})).mappings().first()
                if existing_asset:
                    old_artwork_path = existing_asset["local_path"]
                    await session.execute(text("""
                        UPDATE entry_assets
                        SET url=:url, local_path=:local_path
                        WHERE id=:asset_id
                    """), {
                        "url": image_url,
                        "local_path": local_artwork,
                        "asset_id": existing_asset["id"],
                    })
                else:
                    await session.execute(text("""
                        INSERT INTO entry_assets (
                            collection_entry_id, asset_kind, url, local_path,
                            alt_text, source_provider_id
                        ) VALUES (
                            :entry_id, 'cover', :url, :local_path, :alt, :provider_id
                        )
                    """), {
                        "entry_id": entry_id,
                        "url": image_url,
                        "local_path": local_artwork,
                        "alt": f"Artwork for {entry.display_name}",
                        "provider_id": provider_id,
                    })
    await session.execute(text("""
        UPDATE entry_source_records SET imported_at=now()
        WHERE collection_entry_id=:entry_id AND source_url=:source_url
    """), {"entry_id": entry_id, "source_url": source_url})
    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        remove_cached_artwork([new_artwork_path])
        raise HTTPException(status_code=409, detail="Could not apply VGCollect updates") from exc
    remove_cached_artwork([old_artwork_path], keep=new_artwork_path)
    return RedirectResponse(f"/collection/{entry_id}", status_code=303)
