import os
import sys

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.audit import Audit, AuditStatus
from app.models.user import User, PlanType
from app.services.branding_service import get_branding_for_pdf

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "packages", "geo-core"))


def _require_paid_plan(user: User) -> None:
    if user.plan == PlanType.free:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="PDF reports require a Starter plan or higher. Upgrade to access.",
        )


def _build_audit_data(audit: Audit) -> dict:
    results = audit.results or {}
    return {
        "url": audit.url,
        "geo_score": audit.geo_score or 0,
        "citability_score": audit.citability_score or 0,
        "brand_score": audit.brand_score or 0,
        "eeat_score": audit.eeat_score or 0,
        "technical_score": audit.technical_score or 0,
        "schema_score": audit.schema_score or 0,
        "platform_score": audit.platform_score or 0,
        "business_type": audit.business_type,
        "completed_at": audit.completed_at,
        "platform_breakdown": audit.platform_breakdown or results.get("platform_breakdown") or {},
        "score_breakdown": audit.score_breakdown or results.get("score_breakdown") or {},
        "benchmark_context": audit.benchmark_context or results.get("benchmark_context") or {},
        "issues": results.get("issues") or [],
        "action_plan": results.get("action_plan") or [],
    }


async def generate_and_save_pdf(db: AsyncSession, audit: Audit, user: User, project=None) -> str:
    from geo_core.pdf import generate_report

    branding = await get_branding_for_pdf(db, user, project)
    audit_data = _build_audit_data(audit)

    if branding.get("logo_path"):
        abs_logo = os.path.join(settings.data_dir, branding["logo_path"])
        if os.path.exists(abs_logo):
            branding["logo_path"] = abs_logo
        else:
            branding["logo_path"] = None

    pdf_bytes = generate_report(audit_data, branding)

    relative_path = f"reports/{user.id}/{audit.id}.pdf"
    abs_path = os.path.join(settings.data_dir, relative_path)
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    with open(abs_path, "wb") as f:
        f.write(pdf_bytes)

    audit.pdf_path = relative_path
    await db.commit()

    return relative_path


async def get_pdf_path(db: AsyncSession, audit: Audit, user: User) -> str:
    _require_paid_plan(user)

    if not audit.pdf_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PDF report has not been generated yet. Use the regenerate endpoint.",
        )

    abs_path = os.path.join(settings.data_dir, audit.pdf_path)
    if not os.path.exists(abs_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PDF file not found on disk. Try regenerating.",
        )

    return abs_path


async def regenerate_pdf(db: AsyncSession, audit: Audit, user: User, project=None) -> str:
    _require_paid_plan(user)

    if audit.status != AuditStatus.completed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="PDF can only be generated for completed audits.",
        )

    return await generate_and_save_pdf(db, audit, user, project)
