"""Celery background tasks for asynchronous and scheduled pipeline execution."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.app.db.session import SessionLocal
from backend.app.models.entities import Dataset, Execution, Pipeline
from backend.app.services.pipeline_service import (
    create_pending_execution,
    run_existing_execution,
)
from backend.app.workers.celery_app import celery_app


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@celery_app.task(name="datasentinel.execute_pipeline_task", bind=True)
def execute_pipeline_task(self, execution_id: str) -> dict[str, object]:
    """Run a pending Execution asynchronously via the Core Quality Engine."""
    db = SessionLocal()
    try:
        execution = run_existing_execution(db, execution_id)
        return {
            "execution_id": execution.id,
            "pipeline_id": execution.pipeline_id,
            "status": execution.status,
            "duration_ms": execution.duration_ms,
        }
    finally:
        db.close()


def dispatch_due_pipelines(db, *, now: datetime | None = None, eager: bool = False) -> list[str]:
    """Find enabled scheduled pipelines that are due and trigger executions.

    Separated from the Celery task wrapper so Beat logic can be unit-tested cleanly.
    """
    current_time = _as_utc(now) or _utcnow()
    pipelines = (
        db.query(Pipeline)
        .filter(Pipeline.schedule_enabled.is_(True))
        .all()
    )

    triggered_execution_ids: list[str] = []
    for pipeline in pipelines:
        interval = pipeline.schedule_interval_minutes
        if not interval or interval < 1:
            continue

        last_run = _as_utc(pipeline.last_scheduled_at)
        if last_run is not None and current_time - last_run < timedelta(minutes=interval):
            continue

        dataset_id = pipeline.reference_dataset_id
        if dataset_id is None:
            latest_ds = db.query(Dataset).order_by(Dataset.created_at.desc()).first()
            if latest_ds is None:
                continue
            dataset_id = latest_ds.id

        execution: Execution = create_pending_execution(db, pipeline.id, dataset_id)
        pipeline.last_scheduled_at = current_time
        db.commit()

        if eager:
            run_existing_execution(db, execution.id)
        else:
            async_result = execute_pipeline_task.delay(execution.id)
            execution.celery_task_id = async_result.id
            db.commit()

        triggered_execution_ids.append(execution.id)

    return triggered_execution_ids


@celery_app.task(name="datasentinel.run_scheduled_pipelines")
def run_scheduled_pipelines() -> dict[str, object]:
    """Celery Beat periodic task that queues due scheduled pipelines."""
    db = SessionLocal()
    try:
        execution_ids = dispatch_due_pipelines(db)
        return {"triggered_count": len(execution_ids), "execution_ids": execution_ids}
    finally:
        db.close()
