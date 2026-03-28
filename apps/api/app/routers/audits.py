import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.auth import CurrentUser
from app.schemas.audit import AuditResponse, AuditDetailResponse
from app.services import audit_service

router = APIRouter(prefix="/api/v1/audits", tags=["audits"])


@router.get("/recent", response_model=list[AuditResponse])
async def recent_audits(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    return await audit_service.get_recent_audits(db, user)


@router.post("/{audit_id}/retry", response_model=AuditResponse)
async def retry_audit(
    audit_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    return await audit_service.retry_audit(db, user, str(audit_id))
