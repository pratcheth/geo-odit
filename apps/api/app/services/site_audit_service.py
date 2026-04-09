from celery import Celery
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.project import Project
from app.models.site_audit import (
    SiteAudit,
    SiteAuditStatus,
    SiteAuditType,
    AuditRole,
)
from app.models.audit import Audit, AuditStatus
from app.models.user import User
from app.schemas.site_audit import SiteAuditCreate, CompetitorComparisonCreate
from app.services.usage_service import UsageService

celery_app = Celery(broker=settings.redis_url)
usage_service = UsageService()


async def _enforce_quota(
    db: AsyncSession, user: User, audit_type: SiteAuditType
) -> None:
    allowed, reason = await usage_service.can_run_site_audit(db, user, audit_type)
    if not allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason)


async def create_multi_page_audit(
    db: AsyncSession, user: User, project: Project, data: SiteAuditCreate
) -> SiteAudit:
    """Create a multi-page site audit parent row and dispatch the worker task.

    The worker handles discovery (sitemap/robots/crawl), child audit creation,
    and aggregation. The API just records intent.
    """
    await _enforce_quota(db, user, SiteAuditType.multi_page)

    limits = usage_service.get_site_audit_limits(user)
    # Clamp requested max_pages to plan ceiling — silently, since the quota
    # is a plan constraint and the user already agreed to their plan. We
    # surface the effective value in the response so the frontend can show it.
    effective_max_pages = min(data.max_pages, limits["max_pages"])
    if effective_max_pages < 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your plan does not allow multi-page audits.",
        )

    site_audit = SiteAudit(
        user_id=user.id,
        project_id=project.id,
        name=data.name,
        audit_type=SiteAuditType.multi_page,
        seed_url=data.seed_url,
        status=SiteAuditStatus.pending,
        max_pages=effective_max_pages,
    )
    db.add(site_audit)
    await db.commit()
    await db.refresh(site_audit)

    celery_app.send_task(
        "tasks.run_site_audit",
        args=[str(site_audit.id)],
    )
    return site_audit


async def create_competitor_comparison(
    db: AsyncSession, user: User, project: Project, data: CompetitorComparisonCreate
) -> SiteAudit:
    """Create a competitor comparison run (primary + 1-N competitors)."""
    await _enforce_quota(db, user, SiteAuditType.competitor_comparison)

    limits = usage_service.get_site_audit_limits(user)
    if len(data.competitor_urls) > limits["max_competitors"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Your plan allows up to {limits['max_competitors']} competitors. "
                f"Requested: {len(data.competitor_urls)}."
            ),
        )

    # For competitor comparison, max_pages stores "number of entities" (primary + competitors)
    # — used by the worker to pre-size its work and by the frontend to show progress.
    entity_count = 1 + len(data.competitor_urls)

    site_audit = SiteAudit(
        user_id=user.id,
        project_id=project.id,
        name=data.name,
        audit_type=SiteAuditType.competitor_comparison,
        seed_url=data.primary_url,
        status=SiteAuditStatus.pending,
        max_pages=entity_count,
    )
    db.add(site_audit)
    await db.flush()  # need site_audit.id before creating children

    # Pre-create child audits with their roles — the worker will dispatch
    # run_audit for each one. We create them up front so the frontend can
    # render the list immediately with pending status.
    primary_audit = Audit(
        user_id=user.id,
        project_id=project.id,
        site_audit_id=site_audit.id,
        role=AuditRole.primary.value,
        url=data.primary_url,
        status=AuditStatus.pending,
    )
    db.add(primary_audit)
    for comp_url in data.competitor_urls:
        db.add(Audit(
            user_id=user.id,
            project_id=project.id,
            site_audit_id=site_audit.id,
            role=AuditRole.competitor.value,
            url=comp_url,
            status=AuditStatus.pending,
        ))

    await db.commit()
    await db.refresh(site_audit)

    celery_app.send_task(
        "tasks.run_site_audit",
        args=[str(site_audit.id)],
    )
    return site_audit


async def list_project_site_audits(
    db: AsyncSession, user: User, project_id: str, limit: int = 50, offset: int = 0
) -> list[SiteAudit]:
    result = await db.execute(
        select(SiteAudit)
        .where(SiteAudit.project_id == project_id, SiteAudit.user_id == user.id)
        .order_by(SiteAudit.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())


async def get_site_audit(
    db: AsyncSession, user: User, site_audit_id: str
) -> SiteAudit:
    result = await db.execute(
        select(SiteAudit)
        .where(SiteAudit.id == site_audit_id, SiteAudit.user_id == user.id)
        .options(selectinload(SiteAudit.audits))
    )
    site_audit = result.scalar_one_or_none()
    if not site_audit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Site audit not found"
        )
    return site_audit
