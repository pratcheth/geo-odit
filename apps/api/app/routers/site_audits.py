import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.auth import CurrentUser
from app.schemas.site_audit import (
    SiteAuditCreate,
    CompetitorComparisonCreate,
    SiteAuditResponse,
    SiteAuditDetailResponse,
)
from app.services import project_service, site_audit_service

limiter = Limiter(key_func=get_remote_address)

# Nested under /projects for create/list (scoped to a project),
# top-level /site-audits for detail/retrieve (shareable URL).
projects_router = APIRouter(prefix="/api/v1/projects", tags=["site-audits"])
site_audits_router = APIRouter(prefix="/api/v1/site-audits", tags=["site-audits"])


@projects_router.post(
    "/{project_id}/site-audits",
    response_model=SiteAuditResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("5/minute")
async def create_multi_page_audit(
    request: Request,
    project_id: uuid.UUID,
    data: SiteAuditCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    project = await project_service.get_project(db, user, str(project_id))
    return await site_audit_service.create_multi_page_audit(db, user, project, data)


@projects_router.post(
    "/{project_id}/competitor-comparisons",
    response_model=SiteAuditResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("5/minute")
async def create_competitor_comparison(
    request: Request,
    project_id: uuid.UUID,
    data: CompetitorComparisonCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    project = await project_service.get_project(db, user, str(project_id))
    return await site_audit_service.create_competitor_comparison(db, user, project, data)


@projects_router.get(
    "/{project_id}/site-audits", response_model=list[SiteAuditResponse]
)
async def list_project_site_audits(
    project_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    await project_service.get_project(db, user, str(project_id))
    return await site_audit_service.list_project_site_audits(
        db, user, str(project_id), limit=limit, offset=offset
    )


@site_audits_router.get("/{site_audit_id}", response_model=SiteAuditDetailResponse)
async def get_site_audit(
    site_audit_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    return await site_audit_service.get_site_audit(db, user, str(site_audit_id))
