import uuid
from datetime import datetime
from typing import Annotated, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.db.session import get_session
from app.models.collection import AuditEvent, CollectionEntry, EntryContent
from app.models.taxonomy import MediaFormat
from app.schemas.collection import (
    AuditCreate,
    AuditRead,
    CollectionEntryCreate,
    CollectionEntryRead,
    CollectionEntryUpdate,
    EntryContentUpdate,
)
from app.services.numbering import reserve_entry_number

router = APIRouter(prefix="/api/collection", tags=["collection"])
settings = get_settings()


async def commit_or_conflict(session: AsyncSession) -> None:
    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail="The change conflicts with existing collection data or validation rules",
        ) from exc


def entry_detail_statement():
    return select(CollectionEntry).options(
        selectinload(CollectionEntry.contents),
        selectinload(CollectionEntry.media_formats),
    )


async def get_entry_or_404(session: AsyncSession, entry_id: uuid.UUID) -> CollectionEntry:
    statement = entry_detail_statement().where(CollectionEntry.id == entry_id)
    entry = await session.scalar(statement)
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    return entry


async def resolve_media_formats(
    session: AsyncSession,
    media_format_ids: list[uuid.UUID],
) -> list[MediaFormat]:
    if not media_format_ids:
        return []
    formats = list(
        (
            await session.scalars(
                select(MediaFormat).where(MediaFormat.id.in_(set(media_format_ids)))
            )
        ).all()
    )
    if len(formats) != len(set(media_format_ids)):
        raise HTTPException(status_code=422, detail="One or more media formats do not exist")
    return formats


@router.get("", response_model=list[CollectionEntryRead])
async def list_collection_entries(
    session: Annotated[AsyncSession, Depends(get_session)],
    search: Optional[str] = Query(default=None, min_length=1),
    system_id: Optional[uuid.UUID] = None,
    region_id: Optional[uuid.UUID] = None,
    item_type_id: Optional[uuid.UUID] = None,
):
    statement = entry_detail_statement().order_by(CollectionEntry.entry_number.desc())
    if search:
        term = f"%{search.strip()}%"
        statement = statement.where(
            or_(
                CollectionEntry.display_name.ilike(term),
                CollectionEntry.friendly_name.ilike(term),
                CollectionEntry.product_code.ilike(term),
                CollectionEntry.barcode.ilike(term),
            )
        )
    if system_id is not None:
        statement = statement.where(CollectionEntry.system_id == system_id)
    if region_id is not None:
        statement = statement.where(CollectionEntry.region_id == region_id)
    if item_type_id is not None:
        statement = statement.where(CollectionEntry.item_type_id == item_type_id)
    return list((await session.scalars(statement)).all())


@router.post("", response_model=CollectionEntryRead, status_code=201)
async def create_collection_entry(
    payload: CollectionEntryCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    values = payload.model_dump(exclude={"media_format_ids", "purchase_currency"})
    values["purchase_currency"] = "EUR" if values.get("purchase_price") is not None else None
    record = CollectionEntry(**values)
    try:
        record.entry_number = await reserve_entry_number(session, payload.entry_number)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    record.media_formats = await resolve_media_formats(session, payload.media_format_ids)
    session.add(record)
    await commit_or_conflict(session)
    return await get_entry_or_404(session, record.id)


@router.get("/{entry_id}", response_model=CollectionEntryRead)
async def read_collection_entry(
    entry_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    return await get_entry_or_404(session, entry_id)


@router.patch("/{entry_id}", response_model=CollectionEntryRead)
async def update_collection_entry(
    entry_id: uuid.UUID,
    payload: CollectionEntryUpdate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    record = await session.get(CollectionEntry, entry_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")

    values = payload.model_dump(
        exclude_unset=True,
        exclude={"media_format_ids", "entry_number", "purchase_currency"},
    )
    if "purchase_price" in values:
        values["purchase_currency"] = "EUR" if values["purchase_price"] is not None else None
    if "entry_number" in payload.model_fields_set:
        try:
            record.entry_number = await reserve_entry_number(
                session, payload.entry_number, exclude_id=record.id
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
    if values.get("related_entry_id", "not-supplied") is None:
        values.setdefault("relationship_kind", None)
    for key, value in values.items():
        setattr(record, key, value)

    if "media_format_ids" in payload.model_fields_set:
        record.media_formats = await resolve_media_formats(
            session, payload.media_format_ids or []
        )

    await commit_or_conflict(session)
    return await get_entry_or_404(session, entry_id)


@router.patch("/{entry_id}/contents", response_model=CollectionEntryRead)
async def update_entry_contents(
    entry_id: uuid.UUID,
    updates: list[EntryContentUpdate],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    record = await get_entry_or_404(session, entry_id)
    contents = {content.component_key: content for content in record.contents}
    seen: set[str] = set()

    for update in updates:
        key = update.component_key.value
        if key in seen:
            raise HTTPException(status_code=422, detail=f"Duplicate content field: {key}")
        seen.add(key)
        content: EntryContent | None = contents.get(key)
        if content is None:
            raise HTTPException(status_code=404, detail=f"Content field not found: {key}")
        content.status = update.status
        if "description" in update.model_fields_set:
            content.description = update.description

    await commit_or_conflict(session)
    return await get_entry_or_404(session, entry_id)


@router.get("/{entry_id}/audits", response_model=list[AuditRead])
async def list_entry_audits(
    entry_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    entry = await session.get(CollectionEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    statement = (
        select(AuditEvent)
        .where(AuditEvent.collection_entry_id == entry_id)
        .order_by(AuditEvent.audited_at.desc())
    )
    return list((await session.scalars(statement)).all())


@router.post("/{entry_id}/audits", response_model=AuditRead, status_code=201)
async def create_entry_audit(
    entry_id: uuid.UUID,
    payload: AuditCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    entry = await session.get(CollectionEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Collection entry not found")
    entry.last_audited_at = datetime.now(ZoneInfo(settings.timezone)).date()
    audit = AuditEvent(collection_entry_id=entry_id, notes=payload.notes)
    session.add(audit)
    await commit_or_conflict(session)
    await session.refresh(audit)
    return audit
