from collections.abc import AsyncGenerator

import httpx
import pytest
import pytest_asyncio
import respx
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import text

from app.config import settings
from app.db import engine
from app.enrichment import EMBEDDING_DIM
from app.main import app

AUTH_HEADERS = {"Authorization": f"Bearer {settings.api_key}"}


def _unit_vec(index: int) -> list[float]:
    vec = [0.0] * EMBEDDING_DIM
    vec[index] = 1.0
    return vec


@pytest_asyncio.fixture(autouse=True)
async def clean_tables() -> AsyncGenerator[None, None]:
    await engine.dispose()
    yield
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE TABLE projects, resources, topics RESTART IDENTITY CASCADE"))
    await engine.dispose()


@pytest.mark.asyncio
async def test_youtube_oembed_and_embedding_enrichment(monkeypatch) -> None:
    monkeypatch.setattr(settings, "embedding_api_key", "fake-embed-key")
    with respx.mock(assert_all_called=False) as mock:
        mock.get("https://www.youtube.com/oembed").mock(
            return_value=Response(200, json={"title": "Postgres Indexing Deep Dive"})
        )
        mock.post("https://api.openai.com/v1/embeddings").mock(
            return_value=Response(200, json={"data": [{"embedding": _unit_vec(0)}]})
        )
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/resources",
                headers=AUTH_HEADERS,
                json={"url": "https://www.youtube.com/watch?v=abc123", "kind": "youtube"},
            )
    assert resp.status_code == 201
    body = resp.json()
    assert body["title"] == "Postgres Indexing Deep Dive"
    assert body["enrichment_status"] == "complete"


@pytest.mark.asyncio
async def test_youtube_graceful_fallback_when_oembed_and_embedding_fail(monkeypatch) -> None:
    monkeypatch.setattr(settings, "embedding_api_key", "fake-embed-key")
    with respx.mock(assert_all_called=False) as mock:
        mock.get("https://www.youtube.com/oembed").mock(side_effect=httpx.ReadTimeout("timeout"))
        mock.post("https://api.openai.com/v1/embeddings").mock(return_value=Response(500))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/resources",
                headers=AUTH_HEADERS,
                json={"url": "https://www.youtube.com/watch?v=xyz789", "kind": "youtube"},
            )
    assert resp.status_code == 201
    body = resp.json()
    assert body["title"] is None
    assert body["enrichment_status"] == "partial"


@pytest.mark.asyncio
async def test_semantic_search_ranks_pgvector_matches(monkeypatch) -> None:
    monkeypatch.setattr(settings, "embedding_api_key", "fake-embed-key")
    with respx.mock(assert_all_called=False) as mock:
        # First item: database topic -> vector at dim 0
        mock.post("https://api.openai.com/v1/embeddings").mock(
            return_value=Response(200, json={"data": [{"embedding": _unit_vec(0)}]})
        )
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            t = await client.post("/topics", headers=AUTH_HEADERS, json={"title": "Postgres B-tree indexes"})
            assert t.status_code == 201

            # Second item: unrelated cooking project -> orthogonal vector at dim 1
            mock.post("https://api.openai.com/v1/embeddings").mock(
                return_value=Response(200, json={"data": [{"embedding": _unit_vec(1)}]})
            )
            p = await client.post("/projects", headers=AUTH_HEADERS, json={"title": "Pasta timer app"})
            assert p.status_code == 201

            # Search query "database" -> vector at dim 0
            mock.post("https://api.openai.com/v1/embeddings").mock(
                return_value=Response(200, json={"data": [{"embedding": _unit_vec(0)}]})
            )
            search = await client.get("/search?q=database&limit=5", headers=AUTH_HEADERS)
    assert search.status_code == 200
    hits = search.json()
    assert len(hits) == 2
    assert hits[0]["kind"] == "topic"
    assert hits[0]["title"] == "Postgres B-tree indexes"
    assert hits[0]["score"] == 1.0
    assert hits[1]["score"] == 0.0


@pytest.mark.asyncio
async def test_search_returns_503_when_embedding_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(settings, "embedding_api_key", "")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/search?q=database", headers=AUTH_HEADERS)
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "EMBEDDING_UNAVAILABLE"
