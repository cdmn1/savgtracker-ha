from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.collection import CollectionEntry


async def reserve_entry_number(
    session: AsyncSession,
    requested: int | None = None,
    exclude_id: UUID | None = None,
) -> int:
    """Choose the lowest free positive number under a transaction-scoped lock."""
    await session.execute(text("SELECT pg_advisory_xact_lock(731904, 1)"))
    if requested is not None:
        if requested < 1:
            raise ValueError("Item number must be a positive whole number")
        query = select(CollectionEntry.id).where(CollectionEntry.entry_number == requested)
        if exclude_id is not None:
            query = query.where(CollectionEntry.id != exclude_id)
        if await session.scalar(query) is not None:
            raise ValueError(f"Item number {requested} is already in use")
        return requested

    result = await session.scalar(text("""
        SELECT candidate
        FROM generate_series(
            1,
            (SELECT COUNT(*) + 1 FROM collection_entries)
        ) AS candidates(candidate)
        WHERE NOT EXISTS (
            SELECT 1 FROM collection_entries
            WHERE entry_number = candidate
        )
        ORDER BY candidate
        LIMIT 1
    """))
    return int(result or 1)
