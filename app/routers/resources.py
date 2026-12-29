from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_api_key
from app.crud import apply_patch, delete_record, get_record_or_404, list_records
from app.db import get_session
from app.enrichment import enrich_text, fetch_youtube_title
from app.models import Resource
from app.schemas import ItemStatus, ResourceCreate, ResourceKind, ResourceOut, ResourceUpdate

router = APIRouter(
    prefix="/resources",
    tags=["resources"],
    dependencies=[Depends(require_api_key)],
)


@router.get("", response_model=list[ResourceOut])
async def list_resources(
    kind: ResourceKind | None = Query(default=None),
    status_filter: ItemStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> list[Resource]:
    """List saved resources (YouTube links and pages)."""
    filters = []
    if kind:
        filters.append(Resource.kind == kind)
    if status_filter:
        filters.append(Resource.status == status_filter)
    return await list_records(session, Resource, filters=filters, limit=limit, offset=offset)


@router.post("", response_model=ResourceOut, status_code=status.HTTP_201_CREATED)
async def create_resource(
    payload: ResourceCreate,
    session: AsyncSession = Depends(get_session),
) -> Resource:
    """Save a new resource URL; rejects duplicate URLs with 409 Conflict."""
    url_str = str(payload.url)
    title = payload.title
    if payload.kind == "youtube" and not title:
        title = await fetch_youtube_title(url_str)

    embedding, embed_status = await enrich_text(title, payload.notes)
    enrichment_status = "complete" if (embed_status == "complete" and (payload.kind != "youtube" or title)) else "partial"

    resource = Resource(
        kind=payload.kind,
        url=url_str,
        title=title,
        notes=payload.notes,
        status=payload.status,
        embedding=embedding,
        enrichment_status=enrichment_status,
    )
    session.add(resource)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "DUPLICATE_URL", "message": "A resource with this URL already exists."},
        ) from None
    await session.refresh(resource)
    return resource


@router.patch("/{resource_id}", response_model=ResourceOut)
async def update_resource(
    resource_id: int,
    payload: ResourceUpdate,
    session: AsyncSession = Depends(get_session),
) -> Resource:
    """Partially update a saved resource."""
    resource = await get_record_or_404(session, Resource, resource_id, "Resource")
    updates = payload.model_dump(exclude_unset=True)
    return await apply_patch(session, resource, updates)


@router.delete("/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_resource(
    resource_id: int,
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Delete a saved resource by ID."""
    await delete_record(session, Resource, resource_id, "Resource")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
