import os
import uuid

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.branding_settings import BrandingSettings
from app.models.user import User, PlanType
from app.schemas.branding import BrandingUpdate


def _require_agency(user: User) -> None:
    if user.plan != PlanType.agency:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="White-label branding is only available on the Agency plan.",
        )


async def get_branding(db: AsyncSession, user: User) -> BrandingSettings | None:
    _require_agency(user)
    result = await db.execute(
        select(BrandingSettings).where(BrandingSettings.user_id == user.id)
    )
    return result.scalar_one_or_none()


async def upsert_branding(db: AsyncSession, user: User, data: BrandingUpdate) -> BrandingSettings:
    _require_agency(user)
    result = await db.execute(
        select(BrandingSettings).where(BrandingSettings.user_id == user.id)
    )
    settings = result.scalar_one_or_none()

    if settings:
        if data.company_name is not None:
            settings.company_name = data.company_name
        if data.primary_color is not None:
            settings.primary_color = data.primary_color
        if data.footer_text is not None:
            settings.footer_text = data.footer_text
    else:
        settings = BrandingSettings(
            user_id=user.id,
            company_name=data.company_name,
            primary_color=data.primary_color,
            footer_text=data.footer_text,
        )
        db.add(settings)

    await db.commit()
    await db.refresh(settings)
    return settings


ALLOWED_LOGO_TYPES = {"image/png", "image/jpeg"}
MAX_LOGO_SIZE = 2 * 1024 * 1024


async def upload_logo(db: AsyncSession, user: User, file: UploadFile, data_dir: str) -> str:
    _require_agency(user)

    if file.content_type not in ALLOWED_LOGO_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Logo must be PNG or JPEG.")

    content = await file.read()
    if len(content) > MAX_LOGO_SIZE:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Logo must be under 2MB.")

    ext = "png" if file.content_type == "image/png" else "jpg"
    logo_dir = os.path.join(data_dir, "uploads", "logos", str(user.id))
    os.makedirs(logo_dir, exist_ok=True)
    logo_filename = f"logo.{ext}"
    logo_path = os.path.join(logo_dir, logo_filename)

    with open(logo_path, "wb") as f:
        f.write(content)

    relative_path = f"uploads/logos/{user.id}/{logo_filename}"

    result = await db.execute(
        select(BrandingSettings).where(BrandingSettings.user_id == user.id)
    )
    settings = result.scalar_one_or_none()
    if settings:
        settings.logo_path = relative_path
    else:
        settings = BrandingSettings(user_id=user.id, logo_path=relative_path)
        db.add(settings)

    await db.commit()
    return relative_path


async def get_branding_for_pdf(db: AsyncSession, user: User, project=None) -> dict:
    """Resolve branding cascade for PDF generation. Only Agency plan gets custom branding."""
    if user.plan != PlanType.agency:
        return {}

    if project and getattr(project, "branding_overrides", None):
        return project.branding_overrides

    result = await db.execute(
        select(BrandingSettings).where(BrandingSettings.user_id == user.id)
    )
    settings = result.scalar_one_or_none()
    if not settings:
        return {}

    branding = {}
    if settings.company_name:
        branding["company_name"] = settings.company_name
    if settings.primary_color:
        branding["primary_color"] = settings.primary_color
    if settings.footer_text:
        branding["footer_text"] = settings.footer_text
    if settings.logo_path:
        branding["logo_path"] = settings.logo_path
    return branding
