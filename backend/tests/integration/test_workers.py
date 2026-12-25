from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.api.dependencies import get_db
from backend.app.config import settings
from backend.app.db.session import Base
from backend.app.main import app
from backend.app.services.pipeline_service import (
    create_pending_execution,
    run_existing_execution,
)
from backend.app.workers.tasks import dispatch_due_pipelines

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "upload_dir", tmp_path / "uploads")

    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        future=True,
    )
    import backend.app.models.entities  # noqa: F401

    Base.metadata.create_all(bind=test_engine)

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as client:
        yield client, TestingSessionLocal
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


def _seed_pipeline_and_dataset(client: TestClient) -> tuple[str, str]:
    ds = client.post(
        "/api/datasets/upload",
        files={"file": ("clean_sales.csv", (FIXTURES / "clean_sales.csv").read_bytes(), "text/csv")},
    ).json()
    pipeline = client.post(
        "/api/pipelines",
        json={"name": "scheduled_sales", "reference_dataset_id": ds["id"]},
    ).json()
    return pipeline["id"], ds["id"]


def test_async_execute_enqueues_and_returns_202(env) -> None:
    client, _ = env
    pipeline_id, dataset_id = _seed_pipeline_and_dataset(client)

    with patch("backend.app.workers.tasks.execute_pipeline_task.delay") as mock_delay:
        mock_delay.return_value = SimpleNamespace(id="celery-task-123")
        res = client.post(
            f"/api/pipelines/{pipeline_id}/execute?async_run=true",
            json={"dataset_id": dataset_id},
        )

    assert res.status_code == 202
    body = res.json()
    assert body["status"] == "pending"
    assert body["celery_task_id"] == "celery-task-123"
    mock_delay.assert_called_once_with(body["id"])


def test_async_execute_returns_503_when_broker_unavailable(env) -> None:
    client, _ = env
    pipeline_id, dataset_id = _seed_pipeline_and_dataset(client)

    with patch(
        "backend.app.workers.tasks.execute_pipeline_task.delay",
        side_effect=ConnectionError("Redis unreachable"),
    ):
        res = client.post(
            f"/api/pipelines/{pipeline_id}/execute?async_run=true",
            json={"dataset_id": dataset_id},
        )

    assert res.status_code == 503
    executions = client.get(f"/api/executions?pipeline_id={pipeline_id}").json()
    assert len(executions) == 1
    assert executions[0]["status"] == "failed"
    assert "Redis unreachable" in executions[0]["error_message"]


def test_execution_lifecycle_pending_to_passed(env) -> None:
    client, SessionLocal = env
    pipeline_id, dataset_id = _seed_pipeline_and_dataset(client)

    db = SessionLocal()
    try:
        pending = create_pending_execution(db, pipeline_id, dataset_id)
        assert pending.status == "pending"
        assert pending.started_at is None
        assert pending.completed_at is None

        completed = run_existing_execution(db, pending.id)
        assert completed.status == "passed"
        assert completed.started_at is not None
        assert completed.completed_at is not None
        assert completed.summary["failed"] == 0
    finally:
        db.close()


def test_schedule_endpoint_and_beat_dispatch(env) -> None:
    client, SessionLocal = env
    pipeline_id, _ = _seed_pipeline_and_dataset(client)

    # Enable 15-minute schedule
    sched_res = client.patch(
        f"/api/pipelines/{pipeline_id}/schedule",
        json={"schedule_enabled": True, "schedule_interval_minutes": 15},
    )
    assert sched_res.status_code == 200
    assert sched_res.json()["schedule_enabled"] is True
    assert sched_res.json()["schedule_interval_minutes"] == 15

    db = SessionLocal()
    try:
        t0 = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
        # First tick: due immediately because last_scheduled_at is None
        first_ids = dispatch_due_pipelines(db, now=t0, eager=True)
        assert len(first_ids) == 1

        # 5 minutes later: NOT due yet
        second_ids = dispatch_due_pipelines(db, now=t0 + timedelta(minutes=5), eager=True)
        assert second_ids == []

        # 16 minutes later: due again
        third_ids = dispatch_due_pipelines(db, now=t0 + timedelta(minutes=16), eager=True)
        assert len(third_ids) == 1
    finally:
        db.close()

    # Disable schedule
    off_res = client.patch(
        f"/api/pipelines/{pipeline_id}/schedule",
        json={"schedule_enabled": False},
    )
    assert off_res.status_code == 200
    assert off_res.json()["schedule_enabled"] is False
    assert off_res.json()["schedule_interval_minutes"] is None
