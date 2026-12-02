import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.models.taxonomy import ItemType, MediaFormat, Region, System
from app.schemas.taxonomy import (
    ItemTypeCreate,
    ItemTypeRead,
    ItemTypeUpdate,
    MediaFormatCreate,
    MediaFormatUpdate,
    RegionCreate,
    RegionRead,
    RegionUpdate,
    SystemCreate,
    SystemRead,
    SystemUpdate,
    TaxonomyRead,
)

router = APIRouter(prefix="/api/taxonomy", tags=["taxonomy"])

async def commit_or_conflict(session: AsyncSession) -> None:
    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail="The change conflicts with existing taxonomy data or hierarchy rules",
        ) from exc


@router.get("/regions", response_model=list[TaxonomyRead])
async def list_regions(
    session: Annotated[AsyncSession, Depends(get_session)],
    active_only: bool = Query(default=True),
):
    statement = select(Region).order_by(Region.sort_order, Region.name)
    if active_only:
        statement = statement.where(Region.is_active.is_(True))
    return list((await session.scalars(statement)).all())


@router.post("/regions", response_model=RegionRead, status_code=201)
async def create_region(
    payload: RegionCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    record = Region(**payload.model_dump())
    session.add(record)
    await commit_or_conflict(session)
    await session.refresh(record)
    return record


@router.patch("/regions/{record_id}", response_model=RegionRead)
async def update_region(
    record_id: uuid.UUID,
    payload: RegionUpdate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    record = await session.get(Region, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Region not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(record, key, value)
    await commit_or_conflict(session)
    await session.refresh(record)
    return record


@router.get("/systems", response_model=list[SystemRead])
async def list_systems(
    session: Annotated[AsyncSession, Depends(get_session)],
    active_only: bool = Query(default=True),
):
    statement = select(System).order_by(System.sort_order, System.name)
    if active_only:
        statement = statement.where(System.is_active.is_(True))
    return list((await session.scalars(statement)).all())


@router.post("/systems", response_model=SystemRead, status_code=201)
async def create_system(
    payload: SystemCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    record = System(**payload.model_dump())
    session.add(record)
    await commit_or_conflict(session)
    await session.refresh(record)
    return record


@router.patch("/systems/{record_id}", response_model=SystemRead)
async def update_system(
    record_id: uuid.UUID,
    payload: SystemUpdate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    record = await session.get(System, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="System not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(record, key, value)
    await commit_or_conflict(session)
    await session.refresh(record)
    return record


@router.get("/media-formats", response_model=list[TaxonomyRead])
async def list_media_formats(
    session: Annotated[AsyncSession, Depends(get_session)],
    active_only: bool = Query(default=True),
):
    statement = select(MediaFormat).order_by(MediaFormat.sort_order, MediaFormat.name)
    if active_only:
        statement = statement.where(MediaFormat.is_active.is_(True))
    return list((await session.scalars(statement)).all())


@router.post("/media-formats", response_model=TaxonomyRead, status_code=201)
async def create_media_format(
    payload: MediaFormatCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    record = MediaFormat(**payload.model_dump())
    session.add(record)
    await commit_or_conflict(session)
    await session.refresh(record)
    return record


@router.patch("/media-formats/{record_id}", response_model=TaxonomyRead)
async def update_media_format(
    record_id: uuid.UUID,
    payload: MediaFormatUpdate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    record = await session.get(MediaFormat, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Media format not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(record, key, value)
    await commit_or_conflict(session)
    await session.refresh(record)
    return record


@router.get("/types", response_model=list[ItemTypeRead])
async def list_item_types(
    session: Annotated[AsyncSession, Depends(get_session)],
    active_only: bool = Query(default=True),
):
    statement = select(ItemType).order_by(ItemType.sort_order, ItemType.name)
    if active_only:
        statement = statement.where(ItemType.is_active.is_(True))
    return list((await session.scalars(statement)).all())


@router.post("/types", response_model=ItemTypeRead, status_code=201)
async def create_item_type(
    payload: ItemTypeCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    record = ItemType(**payload.model_dump())
    session.add(record)
    await commit_or_conflict(session)
    await session.refresh(record)
    return record


@router.patch("/types/{record_id}", response_model=ItemTypeRead)
async def update_item_type(
    record_id: uuid.UUID,
    payload: ItemTypeUpdate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    record = await session.get(ItemType, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Item type not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(record, key, value)
    await commit_or_conflict(session)
    await session.refresh(record)
    return record
