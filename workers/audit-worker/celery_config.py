import logging
import os

from celery import Celery
from celery.schedules import crontab
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Initialize Sentry for the worker process. Empty DSN = no-op so local dev
# stays quiet. We init here (at import time) so it hooks into Celery's task
# runtime before any tasks register.
_sentry_dsn = os.getenv("SENTRY_DSN", "")
if _sentry_dsn:
    try:
        import sentry_sdk
        from sentry_sdk.integrations.celery import CeleryIntegration
        from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

        sentry_sdk.init(
            dsn=_sentry_dsn,
            environment=os.getenv("SENTRY_ENVIRONMENT", "development"),
            traces_sample_rate=float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.1")),
            send_default_pii=False,
            integrations=[CeleryIntegration(), SqlalchemyIntegration()],
        )
        logger.info("Sentry initialized for audit worker")
    except ImportError:
        logger.warning(
            "SENTRY_DSN is set but sentry-sdk is not installed. "
            "Run: pip install 'sentry-sdk[celery]'"
        )

app = Celery("geo-seo-worker")
app.conf.update(
    broker_url=REDIS_URL,
    result_backend=REDIS_URL,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    task_track_started=True,
    task_time_limit=480,  # 8 minute hard timeout
    task_soft_time_limit=450,  # 7.5 minute soft timeout — allows worst-case retry schedule
    worker_concurrency=2,  # max 2 audits in parallel — keeps Claude API within rate limits
)

# Periodic tasks — requires running celery with `--beat` flag (or a separate
# `celery beat` process). Stale audits get stuck when a worker crashes mid-run;
# without this sweep they'd stay in `running` forever and users would see
# a perpetual spinner.
app.conf.beat_schedule = {
    "cleanup-stale-audits": {
        "task": "tasks.cleanup_stale_audits",
        "schedule": crontab(minute="*/5"),
    },
    # Brand tracking dispatcher — fires every minute, enqueues runs for any
    # tracker whose next_run_at has passed. Cheap query (indexed) so running
    # per-minute is fine; the actual work happens in run_brand_tracker tasks.
    "dispatch-due-brand-trackers": {
        "task": "tasks.dispatch_due_trackers",
        "schedule": crontab(minute="*"),
    },
}

# Auto-discover tasks
app.autodiscover_tasks(["tasks"])
