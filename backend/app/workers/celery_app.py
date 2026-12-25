"""Celery application and Beat schedule configuration."""

from __future__ import annotations

from celery import Celery

from backend.app.config import settings

celery_app = Celery(
    "datasentinel",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["backend.app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    broker_connection_retry_on_startup=False,
    beat_schedule={
        "check-scheduled-pipelines": {
            "task": "datasentinel.run_scheduled_pipelines",
            "schedule": float(settings.celery_beat_interval_seconds),
        }
    },
)
