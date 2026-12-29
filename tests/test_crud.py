from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.config import settings
from app.db import engine
from app.main import app

AUTH_HEADERS = {"Authorization": f"Bearer {settings.api_key}"}


@pytest_asyncio.fixture(autouse=True)
async def clean_db() -> AsyncGenerator[None, None]:
    """Ensure test tables start and end clean without event-loop pool conflicts."""
    await engine.dispose()
    yield
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE TABLE projects, resources, topics RESTART IDENTITY CASCADE"))
    await engine.dispose()


@pytest.mark.asyncio
async def test_projects_requires_auth() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/projects")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHORIZED"


@pytest.mark.asyncio
async def test_project_crud_lifecycle() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        created = await client.post(
            "/projects",
            headers=AUTH_HEADERS,
            json={"title": "Build tracker", "notes": "FastAPI + pgvector"},
        )
        assert created.status_code == 201
        project_id = created.json()["id"]
        assert created.json()["status"] == "todo"

        listed = await client.get("/projects?status=todo", headers=AUTH_HEADERS)
        assert listed.status_code == 200
        assert len(listed.json()) == 1

        updated = await client.patch(
            f"/projects/{project_id}",
            headers=AUTH_HEADERS,
            json={"status": "done"},
        )
        assert updated.status_code == 200
        assert updated.json()["status"] == "done"

        deleted = await client.delete(f"/projects/{project_id}", headers=AUTH_HEADERS)
        assert deleted.status_code == 204

        missing = await client.patch(
            f"/projects/{project_id}",
            headers=AUTH_HEADERS,
            json={"status": "todo"},
        )
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_resource_duplicate_url_returns_409_and_bad_url_returns_422() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        bad = await client.post(
            "/resources",
            headers=AUTH_HEADERS,
            json={"url": "not-a-url", "kind": "youtube"},
        )
        assert bad.status_code == 422
        assert bad.json()["error"]["code"] == "VALIDATION_ERROR"

        first = await client.post(
            "/resources",
            headers=AUTH_HEADERS,
            json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "kind": "youtube"},
        )
        assert first.status_code == 201

        dup = await client.post(
            "/resources",
            headers=AUTH_HEADERS,
            json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "kind": "youtube"},
        )
        assert dup.status_code == 409
        assert dup.json()["error"]["code"] == "DUPLICATE_URL"


@pytest.mark.asyncio
async def test_topic_crud_and_invalid_status_422() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        bad = await client.post(
            "/topics",
            headers=AUTH_HEADERS,
            json={"title": "Postgres indexes", "status": "archived"},
        )
        assert bad.status_code == 422
        assert bad.json()["error"]["code"] == "VALIDATION_ERROR"

        ok = await client.post(
            "/topics",
            headers=AUTH_HEADERS,
            json={"title": "Postgres indexes"},
        )
        assert ok.status_code == 201
        assert ok.json()["status"] == "todo"
