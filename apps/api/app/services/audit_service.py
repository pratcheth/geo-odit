from celery import Celery
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.audit import Audit, AuditStatus
from app.models.project import Project
from app.models.user import User
from app.schemas.audit import AuditCreate
from app.services.usage_service import UsageService

celery_app = Celery(broker=settings.redis_url)
usage_service = UsageService()


async def create_audit(
    db: AsyncSession, user: User, project: Project, data: AuditCreate
) -> Audit:
    # Check usage limit
    can_audit = await usage_service.can_run_audit(db, user)
    if not can_audit:
        limit = usage_service.get_audit_limit(user)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Monthly audit limit reached ({limit} for {user.plan.value} plan). Upgrade for more.",
        )

    # Create audit record
    audit = Audit(
        user_id=user.id,
        project_id=project.id,
        url=data.url,
        status=AuditStatus.pending,
    )
    db.add(audit)
    await db.commit()
    await db.refresh(audit)

    # Dispatch Celery task
    celery_app.send_task(
        "tasks.run_audit",
        args=[str(audit.id), data.url, str(user.id), str(project.id)],
    )

    return audit


async def list_project_audits(
    db: AsyncSession, user: User, project_id: str, limit: int = 50, offset: int = 0
) -> list[Audit]:
    result = await db.execute(
        select(Audit)
        .where(Audit.project_id == project_id, Audit.user_id == user.id)
        .order_by(Audit.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())


async def get_audit(
    db: AsyncSession, user: User, project_id: str, audit_id: str
) -> Audit:
    result = await db.execute(
        select(Audit).where(
            Audit.id == audit_id,
            Audit.project_id == project_id,
            Audit.user_id == user.id,
        )
    )
    audit = result.scalar_one_or_none()
    if not audit:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit not found")
    return audit


async def get_recent_audits(db: AsyncSession, user: User, limit: int = 10) -> list[Audit]:
    result = await db.execute(
        select(Audit)
        .where(Audit.user_id == user.id)
        .order_by(Audit.created_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())


async def retry_audit(db: AsyncSession, user: User, audit_id: str) -> Audit:
    result = await db.execute(
        select(Audit).where(Audit.id == audit_id, Audit.user_id == user.id)
    )
    audit = result.scalar_one_or_none()
    if not audit:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit not found")
    # Allow retry for fully-failed audits AND completed audits with transient
    # agent failures (so users can recover partial results after an Anthropic outage).
    is_partial = audit.status == AuditStatus.completed and bool(audit.failed_agents)
    if audit.status != AuditStatus.failed and not is_partial:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only failed or partially-failed audits can be retried",
        )

    # Reset audit
    audit.status = AuditStatus.pending
    audit.error_message = None
    audit.geo_score = None
    audit.completed_at = None
    audit.failed_agents = None
    await db.commit()
    await db.refresh(audit)

    # Re-dispatch
    celery_app.send_task(
        "tasks.run_audit",
        args=[str(audit.id), audit.url, str(user.id), str(audit.project_id)],
    )

    return audit
