"""PDF report generation for brand tracking snapshots.

Loads a snapshot with all its mentions + the tracker + the project,
plus the full trend history, and hands everything to the geo-core
`generate_brand_tracking_report` entry point.
"""

from __future__ import annotations

import os
import sys
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models.brand_tracker import (
    BrandTracker,
    BrandTrackingSnapshot,
    TrackerStatus,
)
from app.models.project import Project
from app.models.user import PlanType, User
from app.services.branding_service import get_branding_for_pdf

# Ensure geo-core is importable
sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "packages", "geo-core"),
)


def _require_paid_plan(user: User) -> None:
    if user.plan == PlanType.free:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="PDF reports require a Starter plan or higher. Upgrade to access.",
        )


async def _load_context(
    db: AsyncSession,
    user: User,
    tracker_id: uuid.UUID,
    snapshot_id: uuid.UUID,
) -> tuple[BrandTracker, BrandTrackingSnapshot, Project, list[BrandTrackingSnapshot]]:
    """Load tracker, target snapshot (with mentions), project, and trend list."""
    tracker_res = await db.execute(
        select(BrandTracker).where(
            BrandTracker.id == tracker_id,
            BrandTracker.user_id == user.id,
        )
    )
    tracker = tracker_res.scalar_one_or_none()
    if not tracker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tracker not found"
        )

    snap_res = await db.execute(
        select(BrandTrackingSnapshot)
        .where(
            BrandTrackingSnapshot.id == snapshot_id,
            BrandTrackingSnapshot.tracker_id == tracker_id,
        )
        .options(selectinload(BrandTrackingSnapshot.mentions))
    )
    snapshot = snap_res.scalar_one_or_none()
    if not snapshot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Snapshot not found"
        )

    project_res = await db.execute(
        select(Project).where(Project.id == tracker.project_id)
    )
    project = project_res.scalar_one_or_none()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        )

    # Trend: last 30 completed snapshots on this tracker, oldest first
    trend_res = await db.execute(
        select(BrandTrackingSnapshot)
        .where(
            BrandTrackingSnapshot.tracker_id == tracker_id,
            BrandTrackingSnapshot.status == TrackerStatus.completed,
        )
        .order_by(BrandTrackingSnapshot.captured_at.desc())
        .limit(30)
    )
    trend_snapshots = list(trend_res.scalars().all())
    trend_snapshots.reverse()

    return tracker, snapshot, project, trend_snapshots


def _build_snapshot_data(
    tracker: BrandTracker,
    snapshot: BrandTrackingSnapshot,
    project: Project,
    trend_snapshots: list[BrandTrackingSnapshot],
) -> dict:
    results = snapshot.results or {}
    by_platform = results.get("by_platform") or {}
    competitor_sov = results.get("competitor_sov") or {}

    mentions = []
    for m in snapshot.mentions or []:
        platform = m.platform.value if hasattr(m.platform, "value") else str(m.platform)
        mentions.append(
            {
                "prompt": m.prompt,
                "platform": platform,
                "was_mentioned": bool(m.was_mentioned),
                "position": m.position,
                "sentiment": float(m.sentiment) if m.sentiment is not None else None,
                "citation_url": m.citation_url,
                "competitors_mentioned": list(m.competitors_mentioned or []),
                "raw_response_excerpt": m.raw_response_excerpt,
                "api_cost_usd": float(m.api_cost_usd or 0),
                "error": m.error,
            }
        )

    # Sort so that mentioned=True rows float to the top, then by platform, then prompt
    mentions.sort(key=lambda m: (not m["was_mentioned"], m["platform"], m["prompt"]))

    trend = [
        {
            "captured_at": s.captured_at,
            "share_of_voice": float(s.share_of_voice) if s.share_of_voice is not None else 0.0,
        }
        for s in trend_snapshots
        if s.share_of_voice is not None
    ]

    platforms = [
        p.value if hasattr(p, "value") else str(p) for p in (tracker.platforms or [])
    ]

    return {
        "brand_name": tracker.brand_name,
        "project_name": project.name if project else None,
        "captured_at": snapshot.captured_at,
        "status": snapshot.status.value if hasattr(snapshot.status, "value") else str(snapshot.status),
        "share_of_voice": float(snapshot.share_of_voice) if snapshot.share_of_voice is not None else None,
        "citation_rate": float(snapshot.citation_rate) if snapshot.citation_rate is not None else None,
        "avg_position": float(snapshot.avg_position) if snapshot.avg_position is not None else None,
        "sentiment_score": float(snapshot.sentiment_score) if snapshot.sentiment_score is not None else None,
        "total_queries": int(snapshot.total_queries or 0),
        "successful_queries": int(snapshot.successful_queries or 0),
        "cost_usd": float(snapshot.cost_usd or 0),
        "prompts": list(tracker.prompts or []),
        "platforms": platforms,
        "competitors": list(tracker.competitors or []),
        "frequency": tracker.frequency.value if hasattr(tracker.frequency, "value") else str(tracker.frequency),
        "by_platform": by_platform,
        "competitor_sov": competitor_sov,
        "mentions": mentions,
        "trend": trend,
    }


async def generate_snapshot_pdf(
    db: AsyncSession,
    user: User,
    tracker_id: uuid.UUID,
    snapshot_id: uuid.UUID,
) -> tuple[bytes, str]:
    """Render a brand-tracking snapshot PDF and return (bytes, filename)."""
    _require_paid_plan(user)

    tracker, snapshot, project, trend_snapshots = await _load_context(
        db, user, tracker_id, snapshot_id
    )

    if snapshot.status != TrackerStatus.completed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="PDF can only be generated for completed snapshots.",
        )

    from geo_core.pdf import generate_brand_tracking_report

    branding = await get_branding_for_pdf(db, user, project)
    if branding.get("logo_path"):
        abs_logo = os.path.join(settings.data_dir, branding["logo_path"])
        branding["logo_path"] = abs_logo if os.path.exists(abs_logo) else None

    snapshot_data = _build_snapshot_data(tracker, snapshot, project, trend_snapshots)
    pdf_bytes = generate_brand_tracking_report(snapshot_data, branding)

    safe_brand = "".join(c if c.isalnum() or c in "-_" else "_" for c in tracker.brand_name)[:40]
    filename = f"brand-report-{safe_brand}-{snapshot.id}.pdf"
    return pdf_bytes, filename
