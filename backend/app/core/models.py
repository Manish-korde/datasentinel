"""Data models for the standalone core quality engine.

Uses Python standard library dataclasses so the core engine remains completely
independent of web frameworks, ORMs, and task queues.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class CheckStatus(str, Enum):
    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"


class Severity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass(frozen=True)
class ValidationConfig:
    """Thresholds for Phase 1 core quality checks."""

    max_missing_ratio: float = 0.05
    warn_missing_ratio: float = 0.01
    max_duplicate_ratio: float = 0.02
    warn_duplicate_ratio: float = 0.0
    min_row_count: int = 1
    max_row_count: int | None = None

    def __post_init__(self) -> None:
        if not 0.0 <= self.warn_missing_ratio <= self.max_missing_ratio <= 1.0:
            raise ValueError(
                "Missing ratios must satisfy 0 <= warn_missing_ratio <= max_missing_ratio <= 1."
            )
        if not 0.0 <= self.warn_duplicate_ratio <= self.max_duplicate_ratio <= 1.0:
            raise ValueError(
                "Duplicate ratios must satisfy 0 <= warn_duplicate_ratio <= max_duplicate_ratio <= 1."
            )
        if self.min_row_count < 0:
            raise ValueError("min_row_count must be >= 0.")
        if self.max_row_count is not None and self.max_row_count < self.min_row_count:
            raise ValueError("max_row_count must be >= min_row_count.")


@dataclass(frozen=True)
class ColumnProfile:
    """Schema and statistical summary for a single column."""

    name: str
    dtype: str
    inferred_kind: str
    non_null_count: int
    null_count: int
    null_ratio: float
    unique_count: int
    stats: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class DatasetProfile:
    """Schema and summary statistics for an entire dataset."""

    row_count: int
    column_count: int
    duplicate_row_count: int
    duplicate_row_ratio: float
    columns: list[ColumnProfile]


@dataclass(frozen=True)
class CheckResult:
    """Outcome of a single quality validation check."""

    check_name: str
    status: CheckStatus
    severity: Severity
    message: str
    column: str | None = None
    observed: Any = None
    threshold: Any = None


@dataclass(frozen=True)
class ExecutionReport:
    """Structured JSON-serializable output of a quality validation run."""

    execution_id: str
    dataset_name: str
    source_path: str
    timestamp_utc: str
    status: CheckStatus
    duration_ms: float
    profile: DatasetProfile | None
    checks: list[CheckResult]
    summary: dict[str, int]
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert report to a plain JSON-serializable dictionary."""
        return _serialize(asdict(self))


def _serialize(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {k: _serialize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_serialize(v) for v in value]
    return value
