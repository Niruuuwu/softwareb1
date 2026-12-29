import httpx

from app.config import settings
from app.logging_config import get_logger

EMBEDDING_DIM = 1536
logger = get_logger("app.enrichment")


async def fetch_youtube_title(url: str) -> str | None:
    """Fetch a YouTube video title via public oEmbed; return None on any failure."""
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(
                "https://www.youtube.com/oembed",
                params={"url": url, "format": "json"},
            )
            if resp.status_code != 200:
                logger.warning("youtube_oembed_failed", status_code=resp.status_code)
                return None
            title = resp.json().get("title")
            return str(title).strip() if title else None
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("youtube_oembed_failed", error=str(exc))
        return None


async def fetch_embedding(text: str) -> list[float] | None:
    """Generate a 1536-dim embedding via OpenAI-compatible API; return None on failure."""
    cleaned = text.strip()
    if not cleaned or not settings.embedding_api_key:
        return None
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.post(
                f"{settings.embedding_base_url.rstrip('/')}/embeddings",
                headers={"Authorization": f"Bearer {settings.embedding_api_key}"},
                json={"model": settings.embedding_model, "input": cleaned},
            )
            if resp.status_code != 200:
                logger.warning("embedding_failed", status_code=resp.status_code)
                return None
            vector = resp.json()["data"][0]["embedding"]
            if not isinstance(vector, list) or len(vector) != EMBEDDING_DIM:
                logger.warning("embedding_invalid_dimension")
                return None
            return [float(x) for x in vector]
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        logger.warning("embedding_failed", error=str(exc))
        return None


async def enrich_text(title: str | None, notes: str | None) -> tuple[list[float] | None, str]:
    """Build combined text and return (embedding, enrichment_status)."""
    parts = [p.strip() for p in (title, notes) if p and p.strip()]
    if not parts:
        return None, "partial"
    embedding = await fetch_embedding(" — ".join(parts))
    return embedding, ("complete" if embedding is not None else "partial")
