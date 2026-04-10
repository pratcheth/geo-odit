"""Brand tracking worker tasks.

Two tasks:

- `run_brand_tracker(tracker_id)` — executes one snapshot. Loads the
  tracker, creates a BrandTrackingSnapshot row in `pending`, fans out all
  (prompt × platform) queries via `run_tracker_snapshot`, persists mentions
  + aggregates, advances `next_run_at` based on frequency, updates
  `last_run_at`.

- `dispatch_due_trackers()` — beat-scheduled every minute. Selects all
  enabled trackers with `next_run_at <= now()` and dispatches
  `run_brand_tracker` for each. Using a pre-computed column instead of
  computing "is due" in Python keeps the dispatcher O(1) per tracker.

Progress is published to Redis channel `brand_tracker:{id}` so the
frontend can stream status without polling.
"""
import asyncio
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import redis
from sqlalchemy import create_engine, text

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# Add geo-core package to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "packages", "geo-core"))

from celery_config import app
from geo_core.tracking.base import Mention, SnapshotResult
from geo_core.tracking.orchestrator import run_tracker_snapshot

DATABASE_URL = os.getenv("DATABASE_URL", "").replace("+asyncpg", "")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

redis_client = redis.Redis.from_url(REDIS_URL)


def publish_progress(tracker_id: str, event: dict) -> None:
    """Publish a progress event on the tracker's channel."""
    redis_client.publish(f"brand_tracker:{tracker_id}", json.dumps(event, default=str))


def _compute_next_run(frequency: str, from_time: datetime | None = None) -> datetime:
    """Return next scheduled run time. Mirror of the API-side helper."""
    base = from_time or datetime.now(timezone.utc)
    if frequency == "daily":
        return base + timedelta(days=1)
    return base + timedelta(days=7)


def _insert_snapshot(conn, tracker_id: str) -> str:
    """Create a pending snapshot row and return its id."""
    snapshot_id = str(uuid.uuid4())
    conn.execute(
        text(
            """INSERT INTO brand_tracking_snapshots
                (id, tracker_id, captured_at, status, total_queries, successful_queries,
                 cost_usd, created_at, updated_at)
                VALUES (:id, :tid, NOW(), 'pending', 0, 0, 0, NOW(), NOW())"""
        ),
        {"id": snapshot_id, "tid": tracker_id},
    )
    conn.commit()
    return snapshot_id


def _mark_snapshot_running(conn, snapshot_id: str) -> None:
    conn.execute(
        text(
            """UPDATE brand_tracking_snapshots
                SET status = 'running', updated_at = NOW()
                WHERE id = :id"""
        ),
        {"id": snapshot_id},
    )
    conn.commit()


def _persist_snapshot_result(
    conn, snapshot_id: str, tracker_id: str, result: SnapshotResult
) -> None:
    """Write aggregated snapshot + all mention rows."""
    status = "completed" if not result.error_message else "failed"

    conn.execute(
        text(
            """UPDATE brand_tracking_snapshots SET
                 status = :status,
                 share_of_voice = :sov,
                 citation_rate = :citation_rate,
                 avg_position = :avg_position,
                 sentiment_score = :sentiment_score,
                 total_queries = :total,
                 successful_queries = :successful,
                 cost_usd = :cost,
                 results = :results,
                 error_message = :error,
                 updated_at = NOW()
               WHERE id = :id"""
        ),
        {
            "id": snapshot_id,
            "status": status,
            "sov": result.share_of_voice,
            "citation_rate": result.citation_rate,
            "avg_position": result.avg_position,
            "sentiment_score": result.sentiment_score,
            "total": result.total_queries,
            "successful": result.successful_queries,
            "cost": Decimal(str(result.cost_usd)),
            "results": json.dumps(result.results) if result.results else None,
            "error": (result.error_message or "")[:2000] or None,
        },
    )

    for m in result.mentions:
        conn.execute(
            text(
                """INSERT INTO brand_mentions
                    (id, snapshot_id, prompt, platform, was_mentioned, position,
                     citation_url, sentiment, competitors_mentioned,
                     raw_response_excerpt, mention_summary, api_cost_usd, error,
                     created_at, updated_at)
                    VALUES (:id, :sid, :prompt, :platform, :was_mentioned, :position,
                            :citation_url, :sentiment, :competitors_mentioned,
                            :excerpt, :mention_summary, :cost, :error, NOW(), NOW())"""
            ),
            {
                "id": str(uuid.uuid4()),
                "sid": snapshot_id,
                "prompt": m.prompt,
                "platform": m.platform,
                "was_mentioned": m.was_mentioned,
                "position": m.position,
                "citation_url": m.citation_url,
                "sentiment": m.sentiment,
                "competitors_mentioned": json.dumps(m.competitors_mentioned or []),
                "excerpt": (m.raw_response_excerpt or "")[:500] or None,
                "mention_summary": (m.summary or "")[:200] or None,
                "cost": Decimal(str(m.api_cost_usd or 0.0)),
                "error": (m.error or "")[:2000] or None,
            },
        )

    conn.commit()


def _mark_snapshot_failed(conn, snapshot_id: str, error: str) -> None:
    conn.execute(
        text(
            """UPDATE brand_tracking_snapshots
                SET status = 'failed', error_message = :error, updated_at = NOW()
                WHERE id = :id"""
        ),
        {"id": snapshot_id, "error": error[:2000]},
    )
    conn.commit()


def _advance_tracker_schedule(conn, tracker_id: str, frequency: str) -> None:
    """Update last_run_at and bump next_run_at based on frequency."""
    next_run = _compute_next_run(frequency)
    conn.execute(
        text(
            """UPDATE brand_trackers
                SET last_run_at = NOW(),
                    next_run_at = :next_run,
                    updated_at = NOW()
                WHERE id = :id"""
        ),
        {"id": tracker_id, "next_run": next_run},
    )
    conn.commit()


@app.task(bind=True, name="tasks.run_brand_tracker")
def run_brand_tracker(self, tracker_id: str):
    """Execute one tracker snapshot end-to-end."""
    logger.info("BrandTracker run started: id=%s", tracker_id)
    db_engine = create_engine(DATABASE_URL)

    # ── Load tracker config ─────────────────────────────────────────
    with db_engine.connect() as conn:
        row = conn.execute(
            text(
                """SELECT id, user_id, project_id, brand_name, competitors,
                          prompts, platforms, frequency, enabled
                   FROM brand_trackers WHERE id = :id"""
            ),
            {"id": tracker_id},
        ).mappings().fetchone()

        if not row:
            logger.error("BrandTracker not found: %s", tracker_id)
            return {"status": "failed", "error": "tracker not found"}

        tracker = dict(row)

    # JSON columns come back as Python lists already (asyncpg/psycopg2 JSON),
    # but defensive-parse strings just in case.
    def _as_list(v) -> list:
        if v is None:
            return []
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return []
        return list(v)

    brand_name = tracker["brand_name"]
    competitors = _as_list(tracker["competitors"])
    prompts = _as_list(tracker["prompts"])
    platforms = _as_list(tracker["platforms"])
    frequency = tracker["frequency"]

    # ── Create snapshot row ────────────────────────────────────────
    with db_engine.connect() as conn:
        snapshot_id = _insert_snapshot(conn, tracker_id)
        _mark_snapshot_running(conn, snapshot_id)

    publish_progress(tracker_id, {
        "type": "started",
        "snapshot_id": snapshot_id,
        "total_queries": len(prompts) * len(platforms),
    })

    # ── Run orchestrator ───────────────────────────────────────────
    try:
        result: SnapshotResult = asyncio.run(
            run_tracker_snapshot(
                brand_name=brand_name,
                competitors=competitors,
                prompts=prompts,
                platforms=platforms,
                brand_domain=None,
            )
        )
    except Exception as exc:
        logger.error("BrandTracker orchestrator raised: %s", exc, exc_info=True)
        with db_engine.connect() as conn:
            _mark_snapshot_failed(conn, snapshot_id, str(exc))
            # Still advance schedule so a broken tracker doesn't re-fire every
            # minute forever — it'll retry on its normal cadence.
            _advance_tracker_schedule(conn, tracker_id, frequency)
        publish_progress(tracker_id, {
            "type": "failed",
            "snapshot_id": snapshot_id,
            "error": str(exc)[:300],
        })
        raise

    # ── Persist + advance schedule ─────────────────────────────────
    with db_engine.connect() as conn:
        _persist_snapshot_result(conn, snapshot_id, tracker_id, result)
        _advance_tracker_schedule(conn, tracker_id, frequency)

    publish_progress(tracker_id, {
        "type": "completed" if not result.error_message else "failed",
        "snapshot_id": snapshot_id,
        "share_of_voice": result.share_of_voice,
        "successful_queries": result.successful_queries,
        "total_queries": result.total_queries,
        "cost_usd": result.cost_usd,
        "error": result.error_message,
    })

    logger.info(
        "BrandTracker run finished: id=%s snapshot=%s successful=%d/%d sov=%s cost=$%.4f",
        tracker_id, snapshot_id, result.successful_queries, result.total_queries,
        result.share_of_voice, result.cost_usd,
    )
    return {
        "status": "completed" if not result.error_message else "failed",
        "snapshot_id": snapshot_id,
        "share_of_voice": result.share_of_voice,
    }


@app.task(name="tasks.dispatch_due_trackers")
def dispatch_due_trackers():
    """Beat-scheduled dispatcher. Runs every minute.

    Selects all enabled trackers where next_run_at has passed and enqueues
    a run_brand_tracker task for each. Uses a short UPDATE-then-dispatch
    pattern to prevent duplicate dispatch if beat fires twice: we advance
    next_run_at optimistically BEFORE dispatching, so a second call
    within the same minute will see nothing due.
    """
    db_engine = create_engine(DATABASE_URL)

    with db_engine.connect() as conn:
        rows = conn.execute(
            text(
                """SELECT id, frequency FROM brand_trackers
                   WHERE enabled = true
                     AND next_run_at IS NOT NULL
                     AND next_run_at <= NOW()"""
            )
        ).mappings().fetchall()

        dispatched: list[str] = []
        for row in rows:
            tracker_id = str(row["id"])
            frequency = row["frequency"]
            # Optimistically advance next_run_at so a duplicate beat tick
            # doesn't re-dispatch. The worker will overwrite this with the
            # post-run schedule, but either value keeps us out of the due set.
            conn.execute(
                text(
                    """UPDATE brand_trackers
                        SET next_run_at = :next_run, updated_at = NOW()
                        WHERE id = :id"""
                ),
                {"id": tracker_id, "next_run": _compute_next_run(frequency)},
            )
            conn.commit()

            app.send_task("tasks.run_brand_tracker", args=[tracker_id])
            dispatched.append(tracker_id)

    if dispatched:
        logger.info("Dispatched %d due brand trackers: %s", len(dispatched), dispatched)
    return {"dispatched": len(dispatched), "tracker_ids": dispatched}
