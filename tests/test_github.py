from collections.abc import AsyncGenerator
from datetime import date

import httpx
import pytest
import pytest_asyncio
import respx
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import text

from app.config import settings
from app.db import engine
from app.main import app

AUTH_HEADERS = {"Authorization": f"Bearer {settings.api_key}"}


@pytest_asyncio.fixture(autouse=True)
async def clean_github_tables() -> AsyncGenerator[None, None]:
    """Keep github_repos and daily_pushes clean around each test."""
    await engine.dispose()
    yield
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE TABLE daily_pushes, github_repos RESTART IDENTITY CASCADE"))
    await engine.dispose()


def _mock_github_success(router: respx.MockRouter) -> None:
    today_iso = f"{date.today().isoformat()}T10:00:00Z"
    router.get("https://api.github.com/user").mock(return_value=Response(200, json={"login": "niru"}))
    router.get("https://api.github.com/user/repos?per_page=100&sort=pushed").mock(
        return_value=Response(
            200,
            json=[
                {
                    "id": 101,
                    "full_name": "niru/tracker",
                    "description": "Project tracker",
                    "html_url": "https://github.com/niru/tracker",
                    "default_branch": "main",
                    "pushed_at": today_iso,
                }
            ],
        )
    )
    router.get("https://api.github.com/users/niru/events?per_page=100").mock(
        return_value=Response(
            200,
            json=[
                {
                    "type": "PushEvent",
                    "repo": {"id": 101},
                    "created_at": today_iso,
                    "payload": {"commits": [{"sha": "a1"}, {"sha": "b2"}]},
                }
            ],
        )
    )


@pytest.mark.asyncio
async def test_sync_requires_github_token(monkeypatch) -> None:
    monkeypatch.setattr(settings, "github_token", "")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/github/sync", headers=AUTH_HEADERS)
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "GITHUB_NOT_CONFIGURED"


@pytest.mark.asyncio
async def test_sync_is_idempotent_and_populates_repos_and_activity(monkeypatch) -> None:
    monkeypatch.setattr(settings, "github_token", "fake-gh-token")
    with respx.mock(assert_all_called=False) as mock:
        _mock_github_success(mock)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            first = await client.post("/github/sync", headers=AUTH_HEADERS)
            assert first.status_code == 200
            assert first.json() == {"repos_synced": 1, "days_updated": 1}

            # Second sync with same data must not duplicate repos or double push count.
            second = await client.post("/github/sync", headers=AUTH_HEADERS)
            assert second.status_code == 200

            repos = await client.get("/repos", headers=AUTH_HEADERS)
            assert repos.status_code == 200
            assert len(repos.json()) == 1
            assert repos.json()[0]["full_name"] == "niru/tracker"

            activity = await client.get("/activity?days=30", headers=AUTH_HEADERS)
            assert activity.status_code == 200
            assert activity.json() == [{"date": date.today().isoformat(), "pushes": 2}]


@pytest.mark.asyncio
async def test_sync_429_preserves_existing_postgres_data(monkeypatch) -> None:
    monkeypatch.setattr(settings, "github_token", "fake-gh-token")
    with respx.mock(assert_all_called=False) as mock:
        _mock_github_success(mock)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            ok = await client.post("/github/sync", headers=AUTH_HEADERS)
            assert ok.status_code == 200

            # Now GitHub starts returning 429 Too Many Requests.
            mock.get("https://api.github.com/user").mock(return_value=Response(429))
            failed = await client.post("/github/sync", headers=AUTH_HEADERS)
            assert failed.status_code == 503
            assert failed.json()["error"]["code"] == "GITHUB_UNAVAILABLE"

            # Stored Postgres data remains completely intact.
            repos = await client.get("/repos", headers=AUTH_HEADERS)
            assert len(repos.json()) == 1
            activity = await client.get("/activity?days=30", headers=AUTH_HEADERS)
            assert activity.json() == [{"date": date.today().isoformat(), "pushes": 2}]


@pytest.mark.asyncio
async def test_sync_timeout_returns_503(monkeypatch) -> None:
    monkeypatch.setattr(settings, "github_token", "fake-gh-token")
    with respx.mock(assert_all_called=False) as mock:
        mock.get("https://api.github.com/user").mock(side_effect=httpx.ReadTimeout("timed out"))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/github/sync", headers=AUTH_HEADERS)
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "GITHUB_UNAVAILABLE"
