"""
Optional Celery app for background plagiarism jobs (requires Redis).
Start worker: celery -A celery_app worker --loglevel=info
"""
import os

from celery import Celery

redis_url = os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "plagiarism",
    broker=redis_url,
    backend=redis_url,
    include=["tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)
