"""Brand tracking API routes.

Two routers:
- projects_router (nested under /projects/{id}): create/list trackers scoped
  to a project.
- trackers_router (top-level /brand-trackers): detail, update, delete, run
  snapshots — works with tracker IDs directly.
"""

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import Response
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.auth import CurrentUser
from app.schemas.brand_tracking import (
    BrandTrackerCreate,
    BrandTrackerUpdate,
    BrandTrackerResponse,
    BrandTrackingSnapshotResponse,
    BrandTrackingSnapshotDetailResponse,
    BrandTrackingTrendResponse,
    TrendPoint,
    PromptSuggestionRequest,
    PromptSuggestionResponse,
)
from app.services import (
    brand_tracking_report_service,
    brand_tracking_service,
    project_service,
)

limiter = Limiter(key_func=get_remote_address)

projects_router = APIRouter(prefix="/api/v1/projects", tags=["brand-tracking"])
trackers_router = APIRouter(prefix="/api/v1/brand-trackers", tags=["brand-tracking"])


# ── Project-scoped: create + list ──────────────────────────────────────────


@projects_router.post(
    "/{project_id}/brand-trackers",
    response_model=BrandTrackerResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
async def create_brand_tracker(
    request: Request,
    project_id: uuid.UUID,
    data: BrandTrackerCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    project = await project_service.get_project(db, user, str(project_id))
    return await brand_tracking_service.create_tracker(db, user, project, data)


@projects_router.get(
    "/{project_id}/brand-trackers", response_model=list[BrandTrackerResponse]
)
async def list_project_brand_trackers(
    project_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    await project_service.get_project(db, user, str(project_id))
    return await brand_tracking_service.list_project_trackers(db, user, project_id)


# ── Static routes (must come before /{tracker_id} to avoid UUID parsing) ──


@trackers_router.post(
    "/suggest-prompts",
    response_model=PromptSuggestionResponse,
)
@limiter.limit("5/minute")
async def suggest_prompts(
    request: Request,
    data: PromptSuggestionRequest,
    user: CurrentUser,
):
    """Generate AI-powered prompt suggestions for brand tracking."""
    from geo_core.tracking.prompt_helper import suggest_prompts as _suggest

    suggestions = await _suggest(
        brand_name=data.brand_name,
        existing_prompts=data.existing_prompts,
        language=data.language,
    )
    return PromptSuggestionResponse(suggestions=suggestions)


# ── Tracker-scoped: detail, update, delete, run, snapshots, trend ──────────


@trackers_router.get("/{tracker_id}", response_model=BrandTrackerResponse)
async def get_brand_tracker(
    tracker_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    return await brand_tracking_service.get_tracker(db, user, tracker_id)


@trackers_router.patch("/{tracker_id}", response_model=BrandTrackerResponse)
async def update_brand_tracker(
    tracker_id: uuid.UUID,
    data: BrandTrackerUpdate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    return await brand_tracking_service.update_tracker(db, user, tracker_id, data)


@trackers_router.delete("/{tracker_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_brand_tracker(
    tracker_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    await brand_tracking_service.delete_tracker(db, user, tracker_id)
    return None


@trackers_router.post(
    "/{tracker_id}/run-now", status_code=status.HTTP_202_ACCEPTED
)
@limiter.limit("3/minute")
async def run_brand_tracker_now(
    request: Request,
    tracker_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    """Dispatch an ad-hoc tracker run. Heavily rate-limited to prevent
    runaway COGS from users hammering the button.
    """
    await brand_tracking_service.trigger_run_now(db, user, tracker_id)
    return {"status": "queued"}


@trackers_router.get(
    "/{tracker_id}/snapshots",
    response_model=list[BrandTrackingSnapshotResponse],
)
async def list_tracker_snapshots(
    tracker_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return await brand_tracking_service.list_tracker_snapshots(
        db, user, tracker_id, limit=limit, offset=offset
    )


@trackers_router.get(
    "/{tracker_id}/snapshots/{snapshot_id}",
    response_model=BrandTrackingSnapshotDetailResponse,
)
async def get_snapshot_detail(
    tracker_id: uuid.UUID,
    snapshot_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    return await brand_tracking_service.get_snapshot_detail(
        db, user, tracker_id, snapshot_id
    )


@trackers_router.get("/{tracker_id}/snapshots/{snapshot_id}/report")
async def download_snapshot_report(
    tracker_id: uuid.UUID,
    snapshot_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    """Generate and download a brand visibility PDF report for a snapshot."""
    pdf_bytes, filename = await brand_tracking_report_service.generate_snapshot_pdf(
        db, user, tracker_id, snapshot_id
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@trackers_router.get(
    "/{tracker_id}/trend", response_model=BrandTrackingTrendResponse
)
async def get_tracker_trend(
    tracker_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=30, ge=1, le=100),
):
    snapshots = await brand_tracking_service.get_trend(
        db, user, tracker_id, limit=limit
    )
    return BrandTrackingTrendResponse(
        tracker_id=tracker_id,
        points=[
            TrendPoint(
                captured_at=s.captured_at,
                share_of_voice=s.share_of_voice,
                citation_rate=s.citation_rate,
                sentiment_score=s.sentiment_score,
            )
            for s in snapshots
        ],
    )


