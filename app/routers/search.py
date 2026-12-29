from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_api_key
from app.db import get_session
from app.enrichment import fetch_embedding
from app.models import Project, Resource, Topic
from app.schemas import SearchResultOut

router = APIRouter(
    prefix="/search",
    tags=["search"],
    dependencies=[Depends(require_api_key)],
)

_SEARCH_TABLES: list[tuple[Literal["project", "resource", "topic"], type[Project | Resource | Topic]]] = [
    ("project", Project),
    ("resource", Resource),
    ("topic", Topic),
]


@router.get("", response_model=list[SearchResultOut])
async def semantic_search(
    q: str = Query(min_length=1, max_length=500),
    limit: int = Query(default=10, ge=1, le=50),
    session: AsyncSession = Depends(get_session),
) -> list[SearchResultOut]:
    """Search projects, resources, and topics by semantic vector similarity."""
    query_vec = await fetch_embedding(q)
    if query_vec is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "EMBEDDING_UNAVAILABLE", "message": "Embedding service is unavailable or unconfigured."},
        )

    results: list[SearchResultOut] = []
    for kind, model in _SEARCH_TABLES:
        distance_expr = model.embedding.cosine_distance(query_vec).label("distance")
        stmt = (
            select(model, distance_expr)
            .where(model.embedding.is_not(None))
            .order_by(distance_expr.asc())
            .limit(limit)
        )
        rows = (await session.execute(stmt)).all()
        for record, distance in rows:
            url = getattr(record, "url", None) or getattr(record, "repo_url", None)
            results.append(
                SearchResultOut(
                    kind=kind,
                    id=record.id,
                    title=record.title,
                    url=url,
                    status=record.status,
                    score=round(1.0 - float(distance), 4),
                )
            )

    results.sort(key=lambda item: item.score, reverse=True)
    return results[:limit]
