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


class PipelineCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    validation_config: dict[str, Any] = Field(default_factory=dict)
    drift_config: dict[str, Any] = Field(default_factory=dict)
    reference_dataset_id: str | None = None


class BaselineCreateRequest(BaseModel):
    dataset_id: str
    optional_columns: list[str] = Field(default_factory=list)
    allow_extra_columns: bool = True
    column_thresholds: dict[str, dict[str, float]] = Field(default_factory=dict)
    set_as_reference: bool = True


class PipelineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str | None = None
    validation_config: dict[str, Any]
    drift_config: dict[str, Any]
    baseline_schema: dict[str, Any] | None = None
    reference_dataset_id: str | None = None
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
    duration_ms: float
    summary: dict[str, Any]
    report: dict[str, Any]
    created_at: datetime
