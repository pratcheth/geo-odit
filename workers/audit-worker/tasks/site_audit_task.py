"""Site audit worker task — multi-page and competitor comparison runs.

Runs child audits **sequentially** within a single worker task (not via
Celery chord). Rationale:

  1. We only have worker_concurrency=2 — chord would tie up both workers
     for the entire multi-page run, blocking standalone single-page audits.
  2. Sequential execution lets us share the discovery cache (robots.txt +
     brand signals) across children without thread-safety concerns.
  3. Within a single task we already use asyncio for the GeoEngine; batching
     children inside one asyncio loop keeps COGS predictable.

The downside is total wall-time = sum of child durations, but that's OK
because the user is told up-front "multi-page audits take a few minutes".
Progress is published via the existing Redis pub/sub channel using the
SiteAudit's own id so the frontend can stream status per child.
"""
import asyncio
import dataclasses
import json
import logging
import os
import sys
from datetime import datetime

import redis
from sqlalchemy import create_engine, text

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# Add geo-core package to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "packages", "geo-core"))

from celery_config import app
from geo_core.engine import GeoEngine
from geo_core.models import GeoResult
from geo_core.scripts.sitemap_crawler import discover_pages

DATABASE_URL = os.getenv("DATABASE_URL", "").replace("+asyncpg", "")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

redis_client = redis.Redis.from_url(REDIS_URL)


def publish_progress(site_audit_id: str, event: dict) -> None:
    """Publish a progress event on the site-audit's channel.

    Events have shape: {"type": "...", "child_id": "...", "url": "...", ...}
    The frontend subscribes to `site_audit:{id}` and reacts accordingly.
    """
    redis_client.publish(f"site_audit:{site_audit_id}", json.dumps(event, default=str))


def _mark_failed(conn, site_audit_id: str, error: str) -> None:
    conn.execute(
        text("""UPDATE site_audits SET status = 'failed', error_message = :error,
                 updated_at = NOW(), completed_at = NOW() WHERE id = :id"""),
        {"id": site_audit_id, "error": error[:2000]},
    )
    conn.commit()


def _create_child_audit(conn, site_audit_row, url: str, role: str) -> str:
    """Insert a new child audit and return its id."""
    import uuid
    child_id = str(uuid.uuid4())
    conn.execute(
        text("""INSERT INTO audits
                (id, user_id, project_id, site_audit_id, role, url, status, created_at, updated_at)
                VALUES (:id, :uid, :pid, :said, :role, :url, 'pending', NOW(), NOW())"""),
        {
            "id": child_id,
            "uid": str(site_audit_row["user_id"]),
            "pid": str(site_audit_row["project_id"]),
            "said": str(site_audit_row["id"]),
            "role": role,
            "url": url,
        },
    )
    conn.commit()
    return child_id


def _persist_child_result(conn, child_id: str, result: GeoResult) -> None:
    """Update a child audit row with the GeoResult (success path)."""
    results_json = json.dumps(dataclasses.asdict(result), default=str)
    conn.execute(
        text("""UPDATE audits SET
                 status = 'completed',
                 geo_score = :geo_score,
                 citability_score = :citability_score,
                 brand_score = :brand_score,
                 eeat_score = :eeat_score,
                 technical_score = :technical_score,
                 schema_score = :schema_score,
                 platform_score = :platform_score,
                 business_type = :business_type,
                 platform_breakdown = :platform_breakdown,
                 score_breakdown = :score_breakdown,
                 benchmark_context = :benchmark_context,
                 failed_agents = :failed_agents,
                 results = :results,
                 updated_at = NOW(),
                 completed_at = NOW()
             WHERE id = :id"""),
        {
            "id": child_id,
            "geo_score": result.geo_score,
            "citability_score": result.citability_score,
            "brand_score": result.brand_score,
            "eeat_score": result.eeat_score,
            "technical_score": result.technical_score,
            "schema_score": result.schema_score,
            "platform_score": result.platform_score,
            "business_type": result.business_type,
            "platform_breakdown": json.dumps(result.platform_breakdown) if result.platform_breakdown else None,
            "score_breakdown": json.dumps(result.score_breakdown) if result.score_breakdown else None,
            "benchmark_context": json.dumps(result.benchmark_context) if result.benchmark_context else None,
            "failed_agents": json.dumps(result.failed_agents) if result.failed_agents else None,
            "results": results_json,
        },
    )
    conn.commit()


def _persist_child_failure(conn, child_id: str, error: str) -> None:
    conn.execute(
        text("""UPDATE audits SET status = 'failed', error_message = :error,
                 updated_at = NOW(), completed_at = NOW() WHERE id = :id"""),
        {"id": child_id, "error": (error or "")[:1000]},
    )
    conn.commit()


def _aggregate(child_results: list[GeoResult]) -> dict:
    """Compute average scores across successful child audits.

    Used for multi-page aggregate_scores. For competitor_comparison we still
    store the same "average across everything" as a convenience, but the UI
    renders per-entity breakdown by iterating child audits directly.
    """
    successful = [r for r in child_results if r and not r.error]
    if not successful:
        return {"successful_children": 0, "total_children": len(child_results)}

    def avg(attr: str) -> float:
        vals = [getattr(r, attr) for r in successful if getattr(r, attr) is not None]
        return round(sum(vals) / len(vals), 2) if vals else 0.0

    return {
        "successful_children": len(successful),
        "total_children": len(child_results),
        "geo_score": avg("geo_score"),
        "citability_score": avg("citability_score"),
        "brand_score": avg("brand_score"),
        "eeat_score": avg("eeat_score"),
        "technical_score": avg("technical_score"),
        "schema_score": avg("schema_score"),
        "platform_score": avg("platform_score"),
    }


async def _run_single_child(
    engine: GeoEngine,
    url: str,
    cache: dict,
    site_audit_id: str,
    child_id: str,
) -> GeoResult:
    """Run one child audit with progress events."""
    publish_progress(site_audit_id, {
        "type": "child_started",
        "child_id": child_id,
        "url": url,
    })

    def on_progress(step: str, status: str) -> None:
        publish_progress(site_audit_id, {
            "type": "child_step",
            "child_id": child_id,
            "step": step,
            "status": status,
        })

    try:
        result = await engine.run(url, on_progress=on_progress, discovery_cache=cache)
        publish_progress(site_audit_id, {
            "type": "child_completed",
            "child_id": child_id,
            "geo_score": result.geo_score,
            "error": result.error,
        })
        return result
    except Exception as exc:
        logger.error("Child audit raised exception: %s", exc, exc_info=True)
        publish_progress(site_audit_id, {
            "type": "child_failed",
            "child_id": child_id,
            "error": str(exc)[:300],
        })
        # Return a GeoResult with error so the caller can still aggregate
        return GeoResult(url=url, error=str(exc))


@app.task(bind=True, name="tasks.run_site_audit")
def run_site_audit(self, site_audit_id: str):
    """Execute a site audit — multi-page or competitor comparison.

    For multi_page:
        1. Load SiteAudit row, mark running
        2. Discover pages via sitemap/robots/crawl (up to max_pages)
        3. Create child Audit rows (role=primary for seed, role=page for rest)
        4. Run each child sequentially with shared discovery cache
        5. Aggregate, mark completed

    For competitor_comparison:
        1. Load SiteAudit + pre-created child rows (primary + competitors)
        2. Run each child — each gets its OWN discovery cache (different domain)
        3. Aggregate, mark completed
    """
    logger.info("SiteAudit started: id=%s", site_audit_id)
    db_engine = create_engine(DATABASE_URL)

    # ── Load parent row ──────────────────────────────────────────────
    with db_engine.connect() as conn:
        row = conn.execute(
            text("""SELECT id, user_id, project_id, name, audit_type, seed_url, max_pages
                     FROM site_audits WHERE id = :id"""),
            {"id": site_audit_id},
        ).mappings().fetchone()

        if not row:
            logger.error("SiteAudit not found: %s", site_audit_id)
            return {"status": "failed", "error": "site_audit not found"}

        site_audit_row = dict(row)

        conn.execute(
            text("UPDATE site_audits SET status = 'running', updated_at = NOW() WHERE id = :id"),
            {"id": site_audit_id},
        )
        conn.commit()

    publish_progress(site_audit_id, {"type": "started", "audit_type": site_audit_row["audit_type"]})

    try:
        audit_type = site_audit_row["audit_type"]
        geo_engine = GeoEngine()

        if audit_type == "multi_page":
            # ── Discover pages ───────────────────────────────────────
            publish_progress(site_audit_id, {"type": "discovery_started"})
            seed_url = site_audit_row["seed_url"]
            max_pages = int(site_audit_row["max_pages"])
            pages = asyncio.run(discover_pages(seed_url, max_pages=max_pages))
            logger.info("SiteAudit %s discovered %d pages", site_audit_id, len(pages))
            publish_progress(site_audit_id, {"type": "discovery_completed", "pages_count": len(pages)})

            if not pages:
                with db_engine.connect() as conn:
                    _mark_failed(conn, site_audit_id, "No pages discovered for seed URL")
                publish_progress(site_audit_id, {"type": "failed", "error": "no pages discovered"})
                return {"status": "failed", "error": "no pages discovered"}

            # ── Create child audit rows ──────────────────────────────
            child_rows: list[tuple[str, str]] = []  # (child_id, url)
            with db_engine.connect() as conn:
                for i, url in enumerate(pages):
                    role = "primary" if i == 0 else "page"
                    child_id = _create_child_audit(conn, site_audit_row, url, role)
                    child_rows.append((child_id, url))

            # ── Run children with shared cache ───────────────────────
            discovery_cache: dict = {}
            child_results: list[GeoResult] = []

            async def run_all():
                for child_id, url in child_rows:
                    result = await _run_single_child(
                        geo_engine, url, discovery_cache, site_audit_id, child_id
                    )
                    with db_engine.connect() as conn:
                        if result.error:
                            _persist_child_failure(conn, child_id, result.error)
                        else:
                            _persist_child_result(conn, child_id, result)
                    child_results.append(result)

            asyncio.run(run_all())

        elif audit_type == "competitor_comparison":
            # Children were pre-created by the API service — load them in order
            with db_engine.connect() as conn:
                rows = conn.execute(
                    text("""SELECT id, url, role FROM audits
                             WHERE site_audit_id = :id
                             ORDER BY CASE role WHEN 'primary' THEN 0 ELSE 1 END, created_at"""),
                    {"id": site_audit_id},
                ).mappings().fetchall()
                child_rows = [(str(r["id"]), r["url"]) for r in rows]

            # Each competitor is a different domain — separate cache per child.
            child_results = []

            async def run_all_competitors():
                for child_id, url in child_rows:
                    per_domain_cache: dict = {}
                    result = await _run_single_child(
                        geo_engine, url, per_domain_cache, site_audit_id, child_id
                    )
                    with db_engine.connect() as conn:
                        if result.error:
                            _persist_child_failure(conn, child_id, result.error)
                        else:
                            _persist_child_result(conn, child_id, result)
                    child_results.append(result)

            asyncio.run(run_all_competitors())

        else:
            with db_engine.connect() as conn:
                _mark_failed(conn, site_audit_id, f"Unknown audit_type: {audit_type}")
            return {"status": "failed", "error": f"unknown audit_type: {audit_type}"}

        # ── Aggregate and mark completed ────────────────────────────
        aggregate = _aggregate(child_results)
        successful = aggregate["successful_children"]

        if successful == 0:
            with db_engine.connect() as conn:
                _mark_failed(
                    conn,
                    site_audit_id,
                    f"All {len(child_results)} child audits failed",
                )
            publish_progress(site_audit_id, {"type": "failed", "error": "all children failed"})
            return {"status": "failed", "error": "all children failed"}

        with db_engine.connect() as conn:
            conn.execute(
                text("""UPDATE site_audits SET
                         status = 'completed',
                         aggregate_scores = :agg,
                         updated_at = NOW(),
                         completed_at = NOW()
                     WHERE id = :id"""),
                {"id": site_audit_id, "agg": json.dumps(aggregate)},
            )
            conn.commit()

        publish_progress(site_audit_id, {
            "type": "completed",
            "aggregate_scores": aggregate,
        })
        logger.info("SiteAudit completed: id=%s successful=%d/%d",
                    site_audit_id, successful, len(child_results))
        return {"status": "completed", "aggregate_scores": aggregate}

    except Exception as exc:
        logger.error("SiteAudit task raised exception: %s", exc, exc_info=True)
        with db_engine.connect() as conn:
            _mark_failed(conn, site_audit_id, str(exc))
        publish_progress(site_audit_id, {"type": "failed", "error": str(exc)[:300]})
        raise
