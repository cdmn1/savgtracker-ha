import uuid
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_session
from app.models.collection import CollectionEntry, ContentStatus, TrackerStatus
from app.models.taxonomy import ItemType, MediaFormat, Region, System

BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))
router = APIRouter(tags=["web"])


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


async def taxonomy_context(session: AsyncSession) -> dict:
    regions = list((await session.scalars(
        select(Region).where(Region.is_active.is_(True)).order_by(Region.sort_order, Region.name)
    )).all())
    systems = list((await session.scalars(
        select(System).where(System.is_active.is_(True)).order_by(System.sort_order, System.name)
    )).all())
    item_types = list(
        (
            await session.scalars(
                select(ItemType)
                .where(ItemType.is_active.is_(True))
                .order_by(ItemType.sort_order, ItemType.name)
            )
        ).all()
    )
    media_formats = list(
        (
            await session.scalars(
                select(MediaFormat)
                .where(MediaFormat.is_active.is_(True))
                .order_by(MediaFormat.sort_order, MediaFormat.name)
            )
        ).all()
    )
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
        select(CollectionEntry).order_by(CollectionEntry.entry_number.desc()).limit(6)
    )).all())
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"entry_count": total, "recent_entries": recent},
    )


@router.get("/collection")
async def collection_list(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    search = optional_text(request.query_params.get("q"))
    statement = select(CollectionEntry).options(
        selectinload(CollectionEntry.item_type),
        selectinload(CollectionEntry.system),
        selectinload(CollectionEntry.region),
    ).order_by(CollectionEntry.entry_number.desc())
    if search:
        term = f"%{search}%"
        statement = statement.where(
            or_(
                CollectionEntry.display_name.ilike(term),
                CollectionEntry.friendly_name.ilike(term),
                CollectionEntry.product_code.ilike(term),
                CollectionEntry.barcode.ilike(term),
            )
        )
    entries = list((await session.scalars(statement)).all())
    return templates.TemplateResponse(
        request=request,
        name="collection_list.html",
        context={"entries": entries, "search": search or ""},
    )


@router.get("/collection/new")
async def collection_new(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    context = await taxonomy_context(session)
    return templates.TemplateResponse(
        request=request,
        name="collection_new.html",
        context=context | {"error": None},
    )


@router.post("/collection")
async def collection_create(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    form = await request.form()
    try:
        item_type_id = optional_uuid(form.get("item_type_id"))
        if item_type_id is None:
            raise ValueError("Choose an item type")
        purchase_date_text = optional_text(form.get("purchase_date"))
        record = CollectionEntry(
            display_name=str(form.get("display_name", "")).strip(),
            friendly_name=optional_text(form.get("friendly_name")),
            item_type_id=item_type_id,
            system_id=optional_uuid(form.get("system_id")),
            region_id=optional_uuid(form.get("region_id")),
            product_code=optional_text(form.get("product_code")),
            barcode=optional_text(form.get("barcode")),
            release_year=optional_int(form.get("release_year")),
            purchase_price=optional_decimal(form.get("purchase_price")),
            purchase_currency=optional_text(form.get("purchase_currency")),
            purchase_date=(
                date.fromisoformat(purchase_date_text) if purchase_date_text else None
            ),
            vendor=optional_text(form.get("vendor")),
            vendor_comments=optional_text(form.get("vendor_comments")),
            comments=optional_text(form.get("comments")),
            pricecharting_status=TrackerStatus(str(form.get("pricecharting_status", "na"))),
            pricecharting_url=optional_text(form.get("pricecharting_url")),
        )
        media_ids = [uuid.UUID(value) for value in form.getlist("media_format_ids")]
        if media_ids:
            record.media_formats = list((await session.scalars(
                select(MediaFormat).where(MediaFormat.id.in_(set(media_ids)))
            )).all())
        session.add(record)
        await session.commit()
        return RedirectResponse(f"/collection/{record.id}", status_code=303)
    except (ValueError, SQLAlchemyError) as exc:
        await session.rollback()
        context = await taxonomy_context(session)
        return templates.TemplateResponse(
            request=request,
            name="collection_new.html",
            context=context | {"error": str(exc)},
            status_code=400,
        )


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
    ).where(CollectionEntry.id == entry_id)
    entry = await session.scalar(statement)
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    visible_contents = [
        content for content in entry.contents if content.status != ContentStatus.NA
    ]
    return templates.TemplateResponse(
        request=request,
        name="collection_detail.html",
        context={
            "entry": entry,
            "visible_contents": visible_contents,
            "content_fields": entry.contents,
            "statuses": list(ContentStatus),
        },
    )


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
