import asyncio
import json
import logging
import os
import sys

import redis
from sqlalchemy import create_engine, text

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# Add geo-core package to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "packages", "geo-core"))

from celery_config import app
from geo_core.engine import GeoEngine
from geo_core.models import GeoResult

DATABASE_URL = os.getenv("DATABASE_URL", "").replace("+asyncpg", "")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

redis_client = redis.Redis.from_url(REDIS_URL)


def publish_progress(audit_id: str, step: str, status: str) -> None:
    event = json.dumps({"step": step, "status": status})
    redis_client.publish(f"audit:{audit_id}", event)


@app.task(bind=True, name="tasks.run_audit")
def run_audit(self, audit_id: str, url: str, user_id: str, project_id: str):
    """Execute a GEO audit using the 6-dimension engine."""
    logger.info("Audit started: audit_id=%s url=%s user_id=%s project_id=%s", audit_id, url, user_id, project_id)
    db_engine = create_engine(DATABASE_URL)

    with db_engine.connect() as conn:
        conn.execute(
            text("UPDATE audits SET status = 'running', updated_at = NOW() WHERE id = :id"),
            {"id": audit_id},
        )
        conn.commit()

    logger.info("Audit marked as running: audit_id=%s", audit_id)
    publish_progress(audit_id, "discovery", "running")

    def on_progress(step: str, status: str) -> None:
        publish_progress(audit_id, step, status)

    try:
        geo_engine = GeoEngine()
        result: GeoResult = asyncio.run(geo_engine.run(url, on_progress=on_progress))

        if result.error:
            logger.error("Audit failed with engine error: audit_id=%s error=%s", audit_id, result.error)
            with db_engine.connect() as conn:
                conn.execute(
                    text("""UPDATE audits SET status = 'failed', error_message = :error,
                             updated_at = NOW(), completed_at = NOW() WHERE id = :id"""),
                    {"id": audit_id, "error": result.error},
                )
                conn.commit()
            publish_progress(audit_id, "complete", "failed")
            return {"status": "failed", "error": result.error}

        import dataclasses
        results_json = json.dumps(dataclasses.asdict(result), default=str)

        with db_engine.connect() as conn:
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
                         results = :results,
                         updated_at = NOW(),
                         completed_at = NOW()
                     WHERE id = :id"""),
                {
                    "id": audit_id,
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
                    "results": results_json,
                },
            )
            conn.commit()

        logger.info("Audit completed: audit_id=%s geo_score=%s", audit_id, result.geo_score)
        publish_progress(audit_id, "complete", "completed")
        return {"status": "completed", "geo_score": result.geo_score}

    except Exception as exc:
        logger.error("Audit task raised an exception: audit_id=%s", audit_id, exc_info=True)
        with db_engine.connect() as conn:
            conn.execute(
                text("""UPDATE audits SET status = 'failed', error_message = :error,
                         updated_at = NOW(), completed_at = NOW() WHERE id = :id"""),
                {"id": audit_id, "error": str(exc)},
            )
            conn.commit()
        publish_progress(audit_id, "complete", "failed")
        raise
