from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_api_key
from app.crud import apply_patch, delete_record, get_record_or_404, list_records
from app.db import get_session
from app.enrichment import enrich_text
from app.models import Project
from app.schemas import ItemStatus, ProjectCreate, ProjectOut, ProjectUpdate

router = APIRouter(
    prefix="/projects",
    tags=["projects"],
    dependencies=[Depends(require_api_key)],
)


@router.get("", response_model=list[ProjectOut])
async def list_projects(
    status_filter: ItemStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> list[Project]:
    """List projects with optional status filter and pagination."""
    filters = [Project.status == status_filter] if status_filter else []
    return await list_records(session, Project, filters=filters, limit=limit, offset=offset)


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    session: AsyncSession = Depends(get_session),
) -> Project:
    """Create a new project idea."""
    embedding, enrichment_status = await enrich_text(payload.title, payload.notes)
    project = Project(
        title=payload.title,
        notes=payload.notes,
        status=payload.status,
        repo_url=str(payload.repo_url) if payload.repo_url else None,
        embedding=embedding,
        enrichment_status=enrichment_status,
    )
    session.add(project)
    await session.commit()
    await session.refresh(project)
    return project


@router.patch("/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: int,
    payload: ProjectUpdate,
    session: AsyncSession = Depends(get_session),
) -> Project:
    """Partially update a project."""
    project = await get_record_or_404(session, Project, project_id, "Project")
    updates = payload.model_dump(exclude_unset=True)
    if "repo_url" in updates and updates["repo_url"] is not None:
        updates["repo_url"] = str(updates["repo_url"])
    return await apply_patch(session, project, updates)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_project(
    project_id: int,
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Delete a project by ID."""
    await delete_record(session, Project, project_id, "Project")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
