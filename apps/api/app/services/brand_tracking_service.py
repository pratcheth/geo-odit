"""Service layer for brand tracker CRUD and ad-hoc snapshot dispatch."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from celery import Celery
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models.brand_tracker import (
    BrandTracker,
    BrandTrackingSnapshot,
    TrackingFrequency,
    TrackingPlatform,
)
from app.models.project import Project
from app.models.user import User
from app.schemas.brand_tracking import BrandTrackerCreate, BrandTrackerUpdate
from app.services.usage_service import UsageService

celery_app = Celery(broker=settings.redis_url)
usage_service = UsageService()


def _compute_next_run(
    frequency: TrackingFrequency, from_time: datetime | None = None
) -> datetime:
    """Return the next run timestamp for the given frequency.

    Weekly runs are 7 days out, daily runs are 24 hours out. The beat
    dispatcher picks up anything where `next_run_at <= now()`, so any
    future time is fine.
    """
    base = from_time or datetime.now(timezone.utc)
    if frequency == TrackingFrequency.daily:
        return base + timedelta(days=1)
    return base + timedelta(days=7)


async def create_tracker(
    db: AsyncSession,
    user: User,
    project: Project,
    data: BrandTrackerCreate,
) -> BrandTracker:
    """Validate plan quotas and persist a new tracker."""
    platforms_str = [p.value for p in data.platforms]

    allowed, reason = await usage_service.can_create_tracker(
        db,
        user,
        prompt_count=len(data.prompts),
        platform_count=len(data.platforms),
        frequency=data.frequency,
    )
    if not allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason)

    tracker = BrandTracker(
        user_id=user.id,
        project_id=project.id,
        brand_name=data.brand_name,
        competitors=data.competitors,
        prompts=data.prompts,
        platforms=platforms_str,
        frequency=data.frequency,
        enabled=data.enabled,
        next_run_at=_compute_next_run(data.frequency) if data.enabled else None,
    )
    db.add(tracker)
    await db.commit()
    await db.refresh(tracker)
    return tracker


async def update_tracker(
    db: AsyncSession,
    user: User,
    tracker_id: uuid.UUID,
    data: BrandTrackerUpdate,
) -> BrandTracker:
    tracker = await _get_owned_tracker(db, user, tracker_id)

    # Validate new config against quotas if any constraint-relevant field
    # is being updated.
    if any(
        v is not None
        for v in (data.prompts, data.platforms, data.frequency)
    ):
        new_prompts = data.prompts if data.prompts is not None else tracker.prompts
        new_platforms = data.platforms if data.platforms is not None else [
            TrackingPlatform(p) for p in tracker.platforms
        ]
        new_frequency = data.frequency if data.frequency is not None else tracker.frequency

        allowed, reason = await usage_service.can_create_tracker(
            db,
            user,
            prompt_count=len(new_prompts),
            platform_count=len(new_platforms),
            frequency=new_frequency,
        )
        # can_create_tracker counts the existing tracker toward the limit.
        # Updates shouldn't fail on tracker-count, only on config. Ignore
        # "limit reached" errors when updating an existing tracker.
        if not allowed and "limit reached" not in reason.lower():
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason)

    if data.brand_name is not None:
        tracker.brand_name = data.brand_name
    if data.competitors is not None:
        tracker.competitors = data.competitors
    if data.prompts is not None:
        tracker.prompts = data.prompts
    if data.platforms is not None:
        tracker.platforms = [p.value for p in data.platforms]
    if data.frequency is not None:
        tracker.frequency = data.frequency
        # Reschedule if frequency changed
        if tracker.enabled:
            tracker.next_run_at = _compute_next_run(data.frequency)
    if data.enabled is not None:
        tracker.enabled = data.enabled
        if data.enabled and tracker.next_run_at is None:
            tracker.next_run_at = _compute_next_run(tracker.frequency)

    await db.commit()
    await db.refresh(tracker)
    return tracker


async def delete_tracker(
    db: AsyncSession, user: User, tracker_id: uuid.UUID
) -> None:
    tracker = await _get_owned_tracker(db, user, tracker_id)
    await db.delete(tracker)
    await db.commit()


async def list_project_trackers(
    db: AsyncSession, user: User, project_id: uuid.UUID
) -> list[BrandTracker]:
    result = await db.execute(
        select(BrandTracker)
        .where(
            BrandTracker.project_id == project_id,
            BrandTracker.user_id == user.id,
        )
        .order_by(BrandTracker.created_at.desc())
    )
    return list(result.scalars().all())


async def get_tracker(
    db: AsyncSession, user: User, tracker_id: uuid.UUID
) -> BrandTracker:
    return await _get_owned_tracker(db, user, tracker_id)


async def list_tracker_snapshots(
    db: AsyncSession,
    user: User,
    tracker_id: uuid.UUID,
    limit: int = 30,
    offset: int = 0,
) -> list[BrandTrackingSnapshot]:
    # Verify ownership first
    await _get_owned_tracker(db, user, tracker_id)
    result = await db.execute(
        select(BrandTrackingSnapshot)
        .where(BrandTrackingSnapshot.tracker_id == tracker_id)
        .order_by(BrandTrackingSnapshot.captured_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())


async def get_snapshot_detail(
    db: AsyncSession,
    user: User,
    tracker_id: uuid.UUID,
    snapshot_id: uuid.UUID,
) -> BrandTrackingSnapshot:
    await _get_owned_tracker(db, user, tracker_id)
    result = await db.execute(
        select(BrandTrackingSnapshot)
        .where(
            BrandTrackingSnapshot.id == snapshot_id,
            BrandTrackingSnapshot.tracker_id == tracker_id,
        )
        .options(selectinload(BrandTrackingSnapshot.mentions))
    )
    snapshot = result.scalar_one_or_none()
    if not snapshot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Snapshot not found"
        )
    return snapshot


async def trigger_run_now(
    db: AsyncSession, user: User, tracker_id: uuid.UUID
) -> None:
    """Dispatch an ad-hoc tracker run via Celery.

    Does not count against frequency cap — but next_run_at is NOT advanced
    here, so the scheduled run will still fire on its original cadence.
    The worker task takes the tracker_id as argument and creates its own
    snapshot row.
    """
    tracker = await _get_owned_tracker(db, user, tracker_id)
    if not tracker.enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tracker is disabled. Enable it before triggering a run.",
        )
    celery_app.send_task(
        "tasks.run_brand_tracker",
        args=[str(tracker.id)],
    )


async def get_trend(
    db: AsyncSession,
    user: User,
    tracker_id: uuid.UUID,
    limit: int = 30,
) -> list[BrandTrackingSnapshot]:
    """Return the last N completed snapshots, oldest-first, for charting."""
    from app.models.brand_tracker import TrackerStatus

    await _get_owned_tracker(db, user, tracker_id)
    result = await db.execute(
        select(BrandTrackingSnapshot)
        .where(
            BrandTrackingSnapshot.tracker_id == tracker_id,
            BrandTrackingSnapshot.status == TrackerStatus.completed,
        )
        .order_by(BrandTrackingSnapshot.captured_at.desc())
        .limit(limit)
    )
    snapshots = list(result.scalars().all())
    snapshots.reverse()  # oldest -> newest for trend lines
    return snapshots


# ── helpers ────────────────────────────────────────────────────────────────


async def _get_owned_tracker(
    db: AsyncSession, user: User, tracker_id: uuid.UUID
) -> BrandTracker:
    result = await db.execute(
        select(BrandTracker).where(
            BrandTracker.id == tracker_id,
            BrandTracker.user_id == user.id,
        )
    )
    tracker = result.scalar_one_or_none()
    if not tracker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tracker not found"
        )
    return tracker
