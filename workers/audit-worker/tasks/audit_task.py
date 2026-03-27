import asyncio
import json
import os
import uuid
from dataclasses import asdict
from datetime import datetime, timezone

import redis
from sqlalchemy import create_engine, update
from sqlalchemy.orm import Session

from celery_config import app

# Sync DB connection for Celery workers
DATABASE_URL = os.getenv("DATABASE_URL", "").replace("+asyncpg", "")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

redis_client = redis.Redis.from_url(REDIS_URL)


def publish_progress(audit_id: str, step: str, status: str):
    """Publish progress event via Redis Pub/Sub."""
    event = json.dumps({"step": step, "status": status})
    redis_client.publish(f"audit:{audit_id}", event)


@app.task(bind=True, name="tasks.run_audit")
def run_audit(self, audit_id: str, url: str, user_id: str, project_id: str):
    """Execute a GEO audit as a Celery task."""
    from sqlalchemy import create_engine, text
    engine = create_engine(DATABASE_URL)

    # Update status to running
    with engine.connect() as conn:
        conn.execute(
            text("UPDATE audits SET status = 'running', updated_at = NOW() WHERE id = :id"),
            {"id": audit_id},
        )
        conn.commit()

    publish_progress(audit_id, "start", "running")

    try:
        # Import geo-core and run
        from geo_core.engine import GeoEngine

        geo_engine = GeoEngine()

        def on_progress(step, status):
            publish_progress(audit_id, step, status)

        # Run the async engine in a sync context
        result = asyncio.run(geo_engine.run(url, on_progress=on_progress))

        if result.error:
            # Audit fetching/processing failed
            with engine.connect() as conn:
                conn.execute(
                    text("""
                        UPDATE audits SET
                            status = 'failed',
                            error_message = :error,
                            updated_at = NOW(),
                            completed_at = NOW()
                        WHERE id = :id
                    """),
                    {"id": audit_id, "error": result.error},
                )
                conn.commit()
            publish_progress(audit_id, "complete", "failed")
            return {"status": "failed", "error": result.error}

        # Save results
        result_dict = asdict(result)
        with engine.connect() as conn:
            conn.execute(
                text("""
                    UPDATE audits SET
                        status = 'completed',
                        geo_score = :geo_score,
                        citability_score = :citability_score,
                        crawler_score = :crawler_score,
                        brand_score = :brand_score,
                        content_quality_score = :content_quality_score,
                        results = :results,
                        updated_at = NOW(),
                        completed_at = NOW()
                    WHERE id = :id
                """),
                {
                    "id": audit_id,
                    "geo_score": result.geo_score,
                    "citability_score": result.citability_score,
                    "crawler_score": result.crawler_score,
                    "brand_score": result.brand_score,
                    "content_quality_score": result.content_quality_score,
                    "results": json.dumps(result_dict),
                },
            )
            conn.commit()

        publish_progress(audit_id, "complete", "completed")
        return {"status": "completed", "geo_score": result.geo_score}

    except Exception as e:
        with engine.connect() as conn:
            conn.execute(
                text("""
                    UPDATE audits SET
                        status = 'failed',
                        error_message = :error,
                        updated_at = NOW(),
                        completed_at = NOW()
                    WHERE id = :id
                """),
                {"id": audit_id, "error": str(e)},
            )
            conn.commit()

        publish_progress(audit_id, "complete", "failed")
        raise
