from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_api_key
from app.config import settings
from app.db import get_session
from app.github_sync import fetch_github_data, upsert_github_data
from app.models import DailyPush, GithubRepo
from app.schemas import DailyActivityOut, GithubRepoOut, GithubSyncOut

router = APIRouter(
    tags=["github"],
    dependencies=[Depends(require_api_key)],
)


@router.post("/github/sync", response_model=GithubSyncOut)
async def sync_github(session: AsyncSession = Depends(get_session)) -> GithubSyncOut:
    """Fetch repos and recent push events from GitHub and upsert into Postgres."""
    if not settings.github_token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "GITHUB_NOT_CONFIGURED", "message": "GITHUB_TOKEN is not set."},
        )
    repos, push_counts = await fetch_github_data(settings.github_token)
    repos_synced, days_updated = await upsert_github_data(session, repos, push_counts)
    return GithubSyncOut(repos_synced=repos_synced, days_updated=days_updated)


@router.get("/repos", response_model=list[GithubRepoOut])
async def list_repos(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> list[GithubRepo]:
    """List synced GitHub repositories stored in PostgreSQL."""
    stmt = (
        select(GithubRepo)
        .order_by(GithubRepo.pushed_at.desc().nullslast(), GithubRepo.id.desc())
        .limit(limit)
        .offset(offset)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


@router.get("/activity", response_model=list[DailyActivityOut])
async def get_activity(
    days: int = Query(default=365, ge=1, le=730),
    session: AsyncSession = Depends(get_session),
) -> list[DailyActivityOut]:
    """Return daily push counts for the green-dot progress chart."""
    cutoff = date.today() - timedelta(days=days)
    stmt = (
        select(DailyPush.push_date, func.sum(DailyPush.push_count).label("pushes"))
        .where(DailyPush.push_date >= cutoff)
        .group_by(DailyPush.push_date)
        .order_by(DailyPush.push_date.asc())
    )
    rows = (await session.execute(stmt)).all()
    return [DailyActivityOut(date=row.push_date, pushes=int(row.pushes)) for row in rows]
