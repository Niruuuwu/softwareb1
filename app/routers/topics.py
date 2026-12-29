from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_api_key
from app.crud import apply_patch, delete_record, get_record_or_404, list_records
from app.db import get_session
from app.enrichment import enrich_text
from app.models import Topic
from app.schemas import ItemStatus, TopicCreate, TopicOut, TopicUpdate

router = APIRouter(
    prefix="/topics",
    tags=["topics"],
    dependencies=[Depends(require_api_key)],
)


@router.get("", response_model=list[TopicOut])
async def list_topics(
    status_filter: ItemStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> list[Topic]:
    """List learning topics with optional status filter and pagination."""
    filters = [Topic.status == status_filter] if status_filter else []
    return await list_records(session, Topic, filters=filters, limit=limit, offset=offset)


@router.post("", response_model=TopicOut, status_code=status.HTTP_201_CREATED)
async def create_topic(
    payload: TopicCreate,
    session: AsyncSession = Depends(get_session),
) -> Topic:
    """Create a new learning topic."""
    embedding, enrichment_status = await enrich_text(payload.title, payload.notes)
    topic = Topic(
        title=payload.title,
        notes=payload.notes,
        status=payload.status,
        embedding=embedding,
        enrichment_status=enrichment_status,
    )
    session.add(topic)
    await session.commit()
    await session.refresh(topic)
    return topic


@router.patch("/{topic_id}", response_model=TopicOut)
async def update_topic(
    topic_id: int,
    payload: TopicUpdate,
    session: AsyncSession = Depends(get_session),
) -> Topic:
    """Partially update a learning topic."""
    topic = await get_record_or_404(session, Topic, topic_id, "Topic")
    updates = payload.model_dump(exclude_unset=True)
    return await apply_patch(session, topic, updates)


@router.delete("/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_topic(
    topic_id: int,
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Delete a learning topic by ID."""
    await delete_record(session, Topic, topic_id, "Topic")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
