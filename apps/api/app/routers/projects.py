import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.auth import CurrentUser
from app.schemas.project import ProjectCreate, ProjectResponse
from app.schemas.audit import AuditCreate, AuditResponse, AuditDetailResponse
from app.services import project_service
from app.services import audit_service
from app.schemas.branding import BrandingUpdate
from app.services import branding_service

limiter = Limiter(key_func=get_remote_address)

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    data: ProjectCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    return await project_service.create_project(db, user, data)


@router.get("", response_model=list[ProjectResponse])
async def list_projects(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return await project_service.list_projects(db, user, limit=limit, offset=offset)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    return await project_service.get_project(db, user, str(project_id))


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    await project_service.delete_project(db, user, str(project_id))


@router.get("/{project_id}/audits", response_model=list[AuditResponse])
async def list_project_audits(
    project_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    # Verify project ownership
    await project_service.get_project(db, user, str(project_id))
    return await audit_service.list_project_audits(db, user, str(project_id), limit=limit, offset=offset)


@router.post(
    "/{project_id}/audits",
    response_model=AuditResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
async def create_audit(
    request: Request,
    project_id: uuid.UUID,
    data: AuditCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    project = await project_service.get_project(db, user, str(project_id))
    return await audit_service.create_audit(db, user, project, data)


@router.get("/{project_id}/audits/{audit_id}", response_model=AuditDetailResponse)
async def get_audit(
    project_id: uuid.UUID,
    audit_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    return await audit_service.get_audit(db, user, str(project_id), str(audit_id))


@router.put("/{project_id}/branding")
async def update_project_branding(
    project_id: uuid.UUID,
    data: BrandingUpdate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    branding_service._require_agency(user)
    project = await project_service.get_project(db, user, str(project_id))
    overrides = project.branding_overrides or {}
    if data.company_name is not None:
        overrides["company_name"] = data.company_name
    if data.primary_color is not None:
        overrides["primary_color"] = data.primary_color
    if data.footer_text is not None:
        overrides["footer_text"] = data.footer_text
    project.branding_overrides = overrides
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(project, "branding_overrides")
    await db.commit()
    await db.refresh(project)
    return project
