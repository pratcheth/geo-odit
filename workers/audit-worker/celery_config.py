import os
from celery import Celery
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

app = Celery("geo-seo-worker")
app.conf.update(
    broker_url=REDIS_URL,
    result_backend=REDIS_URL,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    task_track_started=True,
    task_time_limit=300,  # 5 minute hard timeout
    task_soft_time_limit=270,  # 4.5 minute soft timeout
    worker_concurrency=2,  # max 2 audits in parallel — keeps Claude API within rate limits
)

# Auto-discover tasks
app.autodiscover_tasks(["tasks"])
