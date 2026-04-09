import os
from datetime import datetime, timezone, timedelta

from sqlalchemy import create_engine, text

from celery_config import app

DATABASE_URL = os.getenv("DATABASE_URL", "").replace("+asyncpg", "")


@app.task(name="tasks.cleanup_stale_audits")
def cleanup_stale_audits():
    """Mark audits stuck in 'running' past the worker hard timeout as failed.

    Must be larger than celery_config.task_time_limit (currently 480s / 8 min)
    to avoid killing audits that are legitimately still in-flight. We use 12
    minutes to give a safety margin for clock skew and DB replication lag.
    """
    engine = create_engine(DATABASE_URL)
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=12)

    with engine.connect() as conn:
        result = conn.execute(
            text("""
                UPDATE audits SET
                    status = 'failed',
                    error_message = 'Audit timed out (worker crash or hang)',
                    updated_at = NOW(),
                    completed_at = NOW()
                WHERE status = 'running' AND created_at < :cutoff
            """),
            {"cutoff": cutoff},
        )
        conn.commit()
        return {"cleaned_up": result.rowcount}
