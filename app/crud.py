from typing import Any, TypeVar

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

ModelT = TypeVar("ModelT")


async def list_records(
    session: AsyncSession,
    model: type[ModelT],
    *,
    filters: list[Any],
    limit: int,
    offset: int,
) -> list[ModelT]:
    """Return paginated records ordered newest-first matching optional filters."""
    stmt = select(model)
    for condition in filters:
        stmt = stmt.where(condition)
    stmt = stmt.order_by(model.id.desc()).limit(limit).offset(offset)  # type: ignore[attr-defined]
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_record_or_404(
    session: AsyncSession,
    model: type[ModelT],
    record_id: int,
    label: str,
) -> ModelT:
    """Fetch a row by primary key or raise 404 with a consistent error payload."""
    record = await session.get(model, record_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": f"{label} {record_id} was not found."},
        )
    return record


async def apply_patch(
    session: AsyncSession,
    record: ModelT,
    updates: dict[str, Any],
) -> ModelT:
    """Apply non-null partial updates, commit, and refresh the row."""
    for field, value in updates.items():
        setattr(record, field, value)
    await session.commit()
    await session.refresh(record)
    return record


async def delete_record(
    session: AsyncSession,
    model: type[ModelT],
    record_id: int,
    label: str,
) -> None:
    """Delete a row by primary key or raise 404 if missing."""
    record = await get_record_or_404(session, model, record_id, label)
    await session.delete(record)
    await session.commit()
