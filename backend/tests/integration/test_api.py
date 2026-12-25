from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.api.dependencies import get_db
from backend.app.config import settings
from backend.app.db.session import Base
from backend.app.main import app

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Provide a TestClient backed by an isolated in-memory SQLite DB & temp upload dir."""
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
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


def test_health_endpoint(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_upload_dataset_and_reject_non_csv(client: TestClient) -> None:
    bad = client.post(
        "/api/datasets/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad.status_code == 400

    clean_bytes = (FIXTURES / "clean_sales.csv").read_bytes()
    res = client.post(
        "/api/datasets/upload",
        files={"file": ("clean_sales.csv", clean_bytes, "text/csv")},
        data={"name": "sales_v1"},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["name"] == "sales_v1"
    assert body["row_count"] == 10
    assert body["column_count"] == 4

    listing = client.get("/api/datasets")
    assert listing.status_code == 200
    assert len(listing.json()) == 1


def test_full_pipeline_lifecycle_and_schema_drift(client: TestClient) -> None:
    # 1. Upload clean reference dataset
    clean_ds = client.post(
        "/api/datasets/upload",
        files={"file": ("clean_sales.csv", (FIXTURES / "clean_sales.csv").read_bytes(), "text/csv")},
    ).json()

    # 2. Upload drifted dataset (type changed on 'amount')
    drifted_ds = client.post(
        "/api/datasets/upload",
        files={
            "file": (
                "schema_type_changed.csv",
                (FIXTURES / "schema_type_changed.csv").read_bytes(),
                "text/csv",
            )
        },
    ).json()

    # 3. Create pipeline
    pipeline_res = client.post(
        "/api/pipelines",
        json={
            "name": "daily_sales_monitor",
            "description": "Checks daily sales CSV quality and schema drift",
            "validation_config": {"max_missing_ratio": 0.05, "max_duplicate_ratio": 0.02},
        },
    )
    assert pipeline_res.status_code == 201
    pipeline_id = pipeline_res.json()["id"]

    # Duplicate pipeline name -> 409 Conflict
    dup_res = client.post("/api/pipelines", json={"name": "daily_sales_monitor"})
    assert dup_res.status_code == 409

    # 4. Set baseline schema from clean dataset
    baseline_res = client.post(
        f"/api/pipelines/{pipeline_id}/baseline",
        json={"dataset_id": clean_ds["id"], "set_as_reference": True},
    )
    assert baseline_res.status_code == 200
    assert baseline_res.json()["baseline_schema"] is not None
    assert baseline_res.json()["reference_dataset_id"] == clean_ds["id"]

    # 5. Execute pipeline on clean dataset -> passed
    exec_clean = client.post(
        f"/api/pipelines/{pipeline_id}/execute",
        json={"dataset_id": clean_ds["id"]},
    )
    assert exec_clean.status_code == 201
    assert exec_clean.json()["status"] == "passed"

    # 6. Execute pipeline on drifted dataset -> failed (schema type changed)
    exec_drift = client.post(
        f"/api/pipelines/{pipeline_id}/execute",
        json={"dataset_id": drifted_ds["id"]},
    )
    assert exec_drift.status_code == 201
    drift_body = exec_drift.json()
    assert drift_body["status"] == "failed"
    assert any(
        c["check_name"] == "schema_type_changed"
        for c in drift_body["report"]["checks"]
    )

    # 7. Verify execution history & single execution retrieval
    history = client.get(f"/api/executions?pipeline_id={pipeline_id}")
    assert history.status_code == 200
    assert len(history.json()) == 2

    fetched = client.get(f"/api/executions/{drift_body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == drift_body["id"]

    # 8. Delete pipeline
    delete_res = client.delete(f"/api/pipelines/{pipeline_id}")
    assert delete_res.status_code == 204
    assert client.get(f"/api/pipelines/{pipeline_id}").status_code == 404


def test_pipeline_invalid_config_and_not_found(client: TestClient) -> None:
    bad_cfg = client.post(
        "/api/pipelines",
        json={
            "name": "bad_pipeline",
            "validation_config": {"warn_missing_ratio": 0.9, "max_missing_ratio": 0.1},
        },
    )
    assert bad_cfg.status_code == 400
    assert client.get("/api/pipelines/does-not-exist").status_code == 404
    assert client.get("/api/datasets/does-not-exist").status_code == 404
    assert client.get("/api/executions/does-not-exist").status_code == 404
