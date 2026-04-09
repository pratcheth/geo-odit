import asyncio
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
from geo_core.pdf import generate_report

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

        # If every analysis agent failed (e.g. API key exhausted, Anthropic
        # outage), the audit has no usable scores — don't masquerade as
        # "completed with score 0", mark it failed so the user sees the real
        # error and can retry. The engine currently runs 5 agents; revisit
        # this constant if that changes.
        TOTAL_AGENTS = 5
        if result.failed_agents and len(result.failed_agents) >= TOTAL_AGENTS:
            first_error = result.failed_agents[0].get("error", "unknown")
            error_msg = f"All {len(result.failed_agents)} analysis agents failed. First error: {first_error[:300]}"
            logger.error("Audit failed — all agents errored: audit_id=%s", audit_id)
            with db_engine.connect() as conn:
                conn.execute(
                    text("""UPDATE audits SET status = 'failed', error_message = :error,
                             failed_agents = :failed,
                             updated_at = NOW(), completed_at = NOW() WHERE id = :id"""),
                    {
                        "id": audit_id,
                        "error": error_msg,
                        "failed": json.dumps(result.failed_agents),
                    },
                )
                conn.commit()
            publish_progress(audit_id, "complete", "failed")
            return {"status": "failed", "error": error_msg}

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
                         failed_agents = :failed_agents,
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
                    "failed_agents": json.dumps(result.failed_agents) if result.failed_agents else None,
                    "results": results_json,
                },
            )
            conn.commit()

        # Generate PDF report
        try:
            with db_engine.connect() as conn:
                plan_row = conn.execute(
                    text("SELECT plan FROM users WHERE id = :id"),
                    {"id": user_id},
                ).fetchone()

            if plan_row and plan_row[0] != "free":
                audit_data = {
                    "url": url,
                    "geo_score": result.geo_score,
                    "citability_score": result.citability_score,
                    "brand_score": result.brand_score,
                    "eeat_score": result.eeat_score,
                    "technical_score": result.technical_score,
                    "schema_score": result.schema_score,
                    "platform_score": result.platform_score,
                    "business_type": result.business_type,
                    "completed_at": datetime.now().isoformat(),
                    "platform_breakdown": result.platform_breakdown or {},
                    "score_breakdown": result.score_breakdown or {},
                    "benchmark_context": result.benchmark_context or {},
                    "issues": [dataclasses.asdict(i) for i in result.issues],
                    "action_plan": [dataclasses.asdict(a) for a in result.action_plan],
                }

                branding = {}
                if plan_row[0] == "agency":
                    with db_engine.connect() as conn:
                        brand_row = conn.execute(
                            text("SELECT company_name, logo_path, primary_color, footer_text FROM branding_settings WHERE user_id = :uid"),
                            {"uid": user_id},
                        ).fetchone()
                    if brand_row:
                        branding = {
                            "company_name": brand_row[0],
                            "logo_path": brand_row[1],
                            "primary_color": brand_row[2],
                            "footer_text": brand_row[3],
                        }

                pdf_bytes = generate_report(audit_data, branding)

                data_dir = os.getenv("DATA_DIR", "/data")
                relative_path = f"reports/{user_id}/{audit_id}.pdf"
                abs_path = os.path.join(data_dir, relative_path)
                os.makedirs(os.path.dirname(abs_path), exist_ok=True)
                with open(abs_path, "wb") as f:
                    f.write(pdf_bytes)

                with db_engine.connect() as conn:
                    conn.execute(
                        text("UPDATE audits SET pdf_path = :path WHERE id = :id"),
                        {"path": relative_path, "id": audit_id},
                    )
                    conn.commit()

                logger.info("PDF generated: audit_id=%s path=%s", audit_id, relative_path)
        except Exception as pdf_exc:
            logger.warning("PDF generation failed (non-fatal): audit_id=%s error=%s", audit_id, pdf_exc)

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
