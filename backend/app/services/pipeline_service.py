"""Service layer for pipeline management, baseline schemas, and executions."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.app.core import (
    DriftConfig,
    SchemaBaseline,
    ValidationConfig,
    run_quality_pipeline,
)
from backend.app.core.ingestion import load_csv
from backend.app.models.entities import Dataset, Execution, Pipeline
from backend.app.schemas.api import (
    BaselineCreateRequest,
    PipelineCreateRequest,
    ScheduleUpdateRequest,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_pipeline(db: Session, payload: PipelineCreateRequest) -> Pipeline:
    """Validate configs and persist a new pipeline definition."""
    val_cfg = payload.validation_config.model_dump()
    drift_cfg = payload.drift_config.model_dump()

    # Cross-field validation using the core engine dataclasses.
    ValidationConfig(**val_cfg)
    DriftConfig(**drift_cfg)

    if payload.reference_dataset_id is not None:
        ref = db.query(Dataset).filter(Dataset.id == payload.reference_dataset_id).first()
        if ref is None:
            raise LookupError(f"Reference dataset not found: {payload.reference_dataset_id}")

    pipeline = Pipeline(
        name=payload.name,
        description=payload.description,
        validation_config=val_cfg,
        drift_config=drift_cfg,
        reference_dataset_id=payload.reference_dataset_id,
    )
    db.add(pipeline)
    db.commit()
    db.refresh(pipeline)
    return pipeline


def list_pipelines(db: Session, *, limit: int = 100) -> list[Pipeline]:
    return db.query(Pipeline).order_by(Pipeline.created_at.desc()).limit(limit).all()


def get_pipeline(db: Session, pipeline_id: str) -> Pipeline | None:
    return db.query(Pipeline).filter(Pipeline.id == pipeline_id).first()


def delete_pipeline(db: Session, pipeline_id: str) -> bool:
    pipeline = get_pipeline(db, pipeline_id)
    if pipeline is None:
        return False
    db.delete(pipeline)
    db.commit()
    return True


def set_pipeline_baseline(
    db: Session,
    pipeline_id: str,
    payload: BaselineCreateRequest,
) -> Pipeline:
    """Build and store a baseline schema on a pipeline from an uploaded dataset."""
    pipeline = get_pipeline(db, pipeline_id)
    if pipeline is None:
        raise LookupError(f"Pipeline not found: {pipeline_id}")

    dataset = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if dataset is None:
        raise LookupError(f"Dataset not found: {payload.dataset_id}")

    df = load_csv(dataset.storage_path)
    baseline = SchemaBaseline.from_dataframe(
        df,
        dataset_name=pipeline.name,
        optional_columns=payload.optional_columns,
        allow_extra_columns=payload.allow_extra_columns,
        column_thresholds=payload.column_thresholds,
    )
    pipeline.baseline_schema = baseline.to_dict()
    if payload.set_as_reference:
        pipeline.reference_dataset_id = dataset.id

    db.commit()
    db.refresh(pipeline)
    return pipeline


def update_pipeline_schedule(
    db: Session,
    pipeline_id: str,
    payload: ScheduleUpdateRequest,
) -> Pipeline:
    """Enable, update, or disable recurring Celery Beat scheduling for a pipeline."""
    pipeline = get_pipeline(db, pipeline_id)
    if pipeline is None:
        raise LookupError(f"Pipeline not found: {pipeline_id}")

    if payload.schedule_enabled and not payload.schedule_interval_minutes:
        raise ValueError("schedule_interval_minutes is required when enabling a schedule.")

    pipeline.schedule_enabled = payload.schedule_enabled
    pipeline.schedule_interval_minutes = (
        payload.schedule_interval_minutes if payload.schedule_enabled else None
    )
    db.commit()
    db.refresh(pipeline)
    return pipeline


def create_pending_execution(
    db: Session,
    pipeline_id: str,
    dataset_id: str,
) -> Execution:
    """Create a pending Execution record before asynchronous processing starts."""
    pipeline = get_pipeline(db, pipeline_id)
    if pipeline is None:
        raise LookupError(f"Pipeline not found: {pipeline_id}")

    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if dataset is None:
        raise LookupError(f"Dataset not found: {dataset_id}")

    execution = Execution(
        pipeline_id=pipeline.id,
        dataset_id=dataset.id,
        status="pending",
        duration_ms=0.0,
        summary={},
        report={},
    )
    db.add(execution)
    db.commit()
    db.refresh(execution)
    return execution


def run_existing_execution(db: Session, execution_id: str) -> Execution:
    """Transition an Execution through running -> passed/warning/failed."""
    execution = get_execution(db, execution_id)
    if execution is None:
        raise LookupError(f"Execution not found: {execution_id}")

    pipeline = get_pipeline(db, execution.pipeline_id)
    dataset = db.query(Dataset).filter(Dataset.id == execution.dataset_id).first()
    if pipeline is None or dataset is None:
        execution.status = "failed"
        execution.error_message = "Associated pipeline or dataset no longer exists."
        execution.completed_at = _utcnow()
        db.commit()
        db.refresh(execution)
        return execution

    execution.status = "running"
    execution.started_at = _utcnow()
    db.commit()

    try:
        validation_config = (
            ValidationConfig(**pipeline.validation_config)
            if pipeline.validation_config
            else ValidationConfig()
        )
        drift_config = (
            DriftConfig(**pipeline.drift_config)
            if pipeline.drift_config
            else DriftConfig()
        )
        baseline = (
            SchemaBaseline.from_dict(pipeline.baseline_schema)
            if pipeline.baseline_schema is not None
            else None
        )

        reference_path: str | None = None
        if pipeline.reference_dataset_id is not None:
            ref_ds = db.query(Dataset).filter(Dataset.id == pipeline.reference_dataset_id).first()
            if ref_ds is not None:
                reference_path = ref_ds.storage_path

        report = run_quality_pipeline(
            dataset.storage_path,
            dataset_name=dataset.name,
            config=validation_config,
            baseline=baseline,
            reference_path=reference_path,
            drift_config=drift_config,
        )

        execution.status = report.status.value
        execution.duration_ms = report.duration_ms
        execution.summary = report.summary
        execution.report = report.to_dict()
        execution.error_message = "; ".join(report.errors) if report.errors else None
    except Exception as exc:
        execution.status = "failed"
        execution.error_message = str(exc)
    finally:
        execution.completed_at = _utcnow()
        db.commit()
        db.refresh(execution)

    return execution


def execute_pipeline(
    db: Session,
    pipeline_id: str,
    dataset_id: str,
) -> Execution:
    """Synchronously execute the Core Quality Engine and persist the Execution."""
    execution = create_pending_execution(db, pipeline_id, dataset_id)
    return run_existing_execution(db, execution.id)


def list_executions(
    db: Session,
    *,
    pipeline_id: str | None = None,
    limit: int = 100,
) -> list[Execution]:
    query = db.query(Execution)
    if pipeline_id is not None:
        query = query.filter(Execution.pipeline_id == pipeline_id)
    return query.order_by(Execution.created_at.desc()).limit(limit).all()


def get_execution(db: Session, execution_id: str) -> Execution | None:
    return db.query(Execution).filter(Execution.id == execution_id).first()
