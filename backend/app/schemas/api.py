"""Pydantic request and response schemas for the FastAPI REST layer."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    filename: str
    file_size_bytes: int
    row_count: int | None = None
    column_count: int | None = None
    created_at: datetime


class ValidationConfigSchema(BaseModel):
    """Typed schema matching core ValidationConfig so Swagger documents exact fields."""

    model_config = ConfigDict(extra="forbid")

    max_missing_ratio: float = Field(default=0.05, ge=0.0, le=1.0)
    warn_missing_ratio: float = Field(default=0.01, ge=0.0, le=1.0)
    max_duplicate_ratio: float = Field(default=0.02, ge=0.0, le=1.0)
    warn_duplicate_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    min_row_count: int = Field(default=1, ge=0)
    max_row_count: int | None = Field(default=None, ge=0)


class DriftConfigSchema(BaseModel):
    """Typed schema matching core DriftConfig so Swagger documents exact fields."""

    model_config = ConfigDict(extra="forbid")

    ks_alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    ks_warn_stat: float = Field(default=0.1, ge=0.0, le=1.0)
    ks_fail_stat: float = Field(default=0.25, ge=0.0, le=1.0)
    psi_warn_threshold: float = Field(default=0.1, ge=0.0)
    psi_fail_threshold: float = Field(default=0.25, ge=0.0)
    zscore_warn_threshold: float = Field(default=2.0, ge=0.0)
    zscore_fail_threshold: float = Field(default=3.0, ge=0.0)
    min_sample_size: int = Field(default=20, ge=2)
    psi_bins: int = Field(default=10, ge=2)
    include_categorical: bool = Field(default=True)


class PipelineCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    validation_config: ValidationConfigSchema = Field(default_factory=ValidationConfigSchema)
    drift_config: DriftConfigSchema = Field(default_factory=DriftConfigSchema)
    reference_dataset_id: str | None = None


class BaselineCreateRequest(BaseModel):
    dataset_id: str
    optional_columns: list[str] = Field(default_factory=list)
    allow_extra_columns: bool = True
    column_thresholds: dict[str, dict[str, float]] = Field(default_factory=dict)
    set_as_reference: bool = True


class ScheduleUpdateRequest(BaseModel):
    schedule_enabled: bool
    schedule_interval_minutes: int | None = Field(default=60, ge=1, le=10080)


class PipelineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str | None = None
    validation_config: dict[str, Any]
    drift_config: dict[str, Any]
    baseline_schema: dict[str, Any] | None = None
    reference_dataset_id: str | None = None
    schedule_enabled: bool = False
    schedule_interval_minutes: int | None = None
    last_scheduled_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ExecutionRequest(BaseModel):
    dataset_id: str


class ExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    pipeline_id: str
    dataset_id: str
    status: str
    celery_task_id: str | None = None
    duration_ms: float
    summary: dict[str, Any]
    report: dict[str, Any]
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
