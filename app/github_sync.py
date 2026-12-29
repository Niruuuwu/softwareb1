from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Any

import httpx
from fastapi import HTTPException, status
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.logging_config import get_logger
from app.models import DailyPush, GithubRepo

GITHUB_API_BASE = "https://api.github.com"
logger = get_logger("app.github_sync")


class _RetryableGitHubError(Exception):
    """Raised on transient GitHub HTTP errors (429 / 5xx) so tenacity retries."""


@retry(
    retry=retry_if_exception_type((httpx.TimeoutException, httpx.TransportError, _RetryableGitHubError)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=0.2, min=0.2, max=1.0),
    reraise=True,
)
async def _github_get(client: httpx.AsyncClient, path: str, token: str) -> Any:
    """Perform a single GitHub GET request with retries on transient failures."""
    response = await client.get(
        f"{GITHUB_API_BASE}{path}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    if response.status_code == 429 or response.status_code >= 500:
        raise _RetryableGitHubError(f"GitHub returned {response.status_code}")
    if response.status_code in (401, 403):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"code": "GITHUB_AUTH_FAILED", "message": "GitHub rejected the configured token."},
        )
    response.raise_for_status()
    return response.json()


def _parse_iso_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def fetch_github_data(token: str) -> tuple[list[dict[str, Any]], dict[tuple[int, date], int]]:
    """Fetch user repos and aggregate recent PushEvent counts per (repo_id, date)."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            user = await _github_get(client, "/user", token)
            repos = await _github_get(client, "/user/repos?per_page=100&sort=pushed", token)
            events = await _github_get(client, f"/users/{user['login']}/events?per_page=100", token)
    except HTTPException:
        raise
    except (httpx.TimeoutException, httpx.TransportError, _RetryableGitHubError, httpx.HTTPStatusError) as exc:
        logger.warning("github_sync_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "GITHUB_UNAVAILABLE", "message": f"GitHub sync failed: {exc}"},
        ) from None

    push_counts: dict[tuple[int, date], int] = defaultdict(int)
    for event in events:
        if event.get("type") != "PushEvent":
            continue
        repo_id = event.get("repo", {}).get("id")
        created_at = _parse_iso_dt(event.get("created_at"))
        if repo_id is None or created_at is None:
            continue
        commit_count = len(event.get("payload", {}).get("commits", [])) or 1
        push_counts[(int(repo_id), created_at.date())] += commit_count

    return repos, dict(push_counts)


async def upsert_github_data(
    session: AsyncSession,
    repos: list[dict[str, Any]],
    push_counts: dict[tuple[int, date], int],
) -> tuple[int, int]:
    """Idempotently upsert repos and daily push counts inside one DB transaction."""
    now = datetime.now(timezone.utc)
    github_to_db_id: dict[int, int] = {}

    for repo in repos:
        stmt = (
            pg_insert(GithubRepo)
            .values(
                github_repo_id=repo["id"],
                full_name=repo["full_name"],
                description=repo.get("description"),
                html_url=repo["html_url"],
                default_branch=repo.get("default_branch"),
                pushed_at=_parse_iso_dt(repo.get("pushed_at")),
                synced_at=now,
            )
            .on_conflict_do_update(
                index_elements=[GithubRepo.github_repo_id],
                set_={
                    "full_name": repo["full_name"],
                    "description": repo.get("description"),
                    "html_url": repo["html_url"],
                    "default_branch": repo.get("default_branch"),
                    "pushed_at": _parse_iso_dt(repo.get("pushed_at")),
                    "synced_at": now,
                },
            )
            .returning(GithubRepo.id, GithubRepo.github_repo_id)
        )
        row = (await session.execute(stmt)).one()
        github_to_db_id[row.github_repo_id] = row.id

    days_updated = 0
    for (github_repo_id, push_date), count in push_counts.items():
        db_repo_id = github_to_db_id.get(github_repo_id)
        if db_repo_id is None:
            continue
        push_stmt = (
            pg_insert(DailyPush)
            .values(repo_id=db_repo_id, push_date=push_date, push_count=count)
            .on_conflict_do_update(
                constraint="uq_daily_pushes_repo_date",
                set_={"push_count": count},
            )
        )
        await session.execute(push_stmt)
        days_updated += 1

    await session.commit()
    return len(github_to_db_id), days_updated
