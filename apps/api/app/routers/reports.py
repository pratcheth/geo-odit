import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.auth import CurrentUser
from app.schemas.report import ReportRegenerateResponse
from app.services import audit_service, project_service, report_service

router = APIRouter(prefix="/api/v1/projects/{project_id}/audits/{audit_id}", tags=["reports"])


@router.get("/report")
async def download_report(
    project_id: uuid.UUID,
    audit_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    audit = await audit_service.get_audit(db, user, str(project_id), str(audit_id))
    abs_path = await report_service.get_pdf_path(db, audit, user)
    return FileResponse(
        abs_path,
        media_type="application/pdf",
        filename=f"geo-audit-{audit_id}.pdf",
    )


@router.post("/report/regenerate", response_model=ReportRegenerateResponse)
async def regenerate_report(
    project_id: uuid.UUID,
    audit_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    project = await project_service.get_project(db, user, str(project_id))
    audit = await audit_service.get_audit(db, user, str(project_id), str(audit_id))
    pdf_path = await report_service.regenerate_pdf(db, audit, user, project)
    return ReportRegenerateResponse(status="ok", pdf_path=pdf_path)
