import os
from datetime import datetime, timezone, timedelta

from sqlalchemy import create_engine, text

from celery_config import app

DATABASE_URL = os.getenv("DATABASE_URL", "").replace("+asyncpg", "")


@app.task(name="tasks.cleanup_stale_audits")
def cleanup_stale_audits():
    """Mark audits stuck in 'running' for >5 minutes as failed."""
    engine = create_engine(DATABASE_URL)
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=5)

    with engine.connect() as conn:
        result = conn.execute(
            text("""
                UPDATE audits SET
                    status = 'failed',
                    error_message = 'Audit timed out after 5 minutes',
                    updated_at = NOW(),
                    completed_at = NOW()
                WHERE status = 'running' AND created_at < :cutoff
            """),
            {"cutoff": cutoff},
        )
        conn.commit()
        return {"cleaned_up": result.rowcount}
