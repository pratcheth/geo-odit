from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.middleware.auth import CurrentUser
from app.schemas.branding import (
    BrandingEmptyResponse,
    BrandingResponse,
    BrandingUpdate,
    LogoUploadResponse,
)
from app.services import branding_service

router = APIRouter(prefix="/api/v1/branding", tags=["branding"])


@router.get("")
async def get_branding(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    result = await branding_service.get_branding(db, user)
    if result is None:
        return BrandingEmptyResponse()
    return BrandingResponse.model_validate(result)


@router.put("", response_model=BrandingResponse)
async def update_branding(
    data: BrandingUpdate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    result = await branding_service.upsert_branding(db, user, data)
    return result


@router.post("/logo", response_model=LogoUploadResponse)
async def upload_logo(
    user: CurrentUser,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    data_dir = getattr(settings, "data_dir", "/data")
    path = await branding_service.upload_logo(db, user, file, data_dir)
    return LogoUploadResponse(logo_path=path)
