"""Schema baseline definition, persistence, and schema drift detection."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from backend.app.core.models import (
    CheckResult,
    CheckStatus,
    DatasetProfile,
    Severity,
)
from backend.app.core.profiling.profiler import profile_dataset


class SchemaError(Exception):
    """Raised when a schema baseline cannot be constructed, loaded, or validated."""


@dataclass(frozen=True)
class ColumnSchema:
    """Expected contract for a single column in a baseline schema."""

    name: str
    dtype: str
    inferred_kind: str
    required: bool = True
    warn_missing_ratio: float | None = None
    max_missing_ratio: float | None = None

    def __post_init__(self) -> None:
        if self.warn_missing_ratio is not None and not 0.0 <= self.warn_missing_ratio <= 1.0:
            raise ValueError(
                f"Column '{self.name}': warn_missing_ratio must be between 0 and 1."
            )
        if self.max_missing_ratio is not None and not 0.0 <= self.max_missing_ratio <= 1.0:
            raise ValueError(
                f"Column '{self.name}': max_missing_ratio must be between 0 and 1."
            )
        if (
            self.warn_missing_ratio is not None
            and self.max_missing_ratio is not None
            and self.warn_missing_ratio > self.max_missing_ratio
        ):
            raise ValueError(
                f"Column '{self.name}': warn_missing_ratio cannot exceed max_missing_ratio."
            )


@dataclass(frozen=True)
class SchemaBaseline:
    """Baseline dataset schema used to detect schema drift across pipeline runs."""

    dataset_name: str
    columns: dict[str, ColumnSchema]
    version: str = "1.0"
    created_at_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    allow_extra_columns: bool = True

    @classmethod
    def from_profile(
        cls,
        profile: DatasetProfile,
        *,
        dataset_name: str,
        optional_columns: Iterable[str] | None = None,
        allow_extra_columns: bool = True,
        column_thresholds: dict[str, dict[str, float]] | None = None,
        version: str = "1.0",
    ) -> SchemaBaseline:
        """Create a baseline schema from an existing ``DatasetProfile``."""
        optional_set = set(optional_columns or ())
        thresholds_map = column_thresholds or {}

        columns: dict[str, ColumnSchema] = {}
        for col in profile.columns:
            overrides = thresholds_map.get(col.name, {})
            columns[col.name] = ColumnSchema(
                name=col.name,
                dtype=col.dtype,
                inferred_kind=col.inferred_kind,
                required=col.name not in optional_set,
                warn_missing_ratio=overrides.get("warn_missing_ratio"),
                max_missing_ratio=overrides.get("max_missing_ratio"),
            )

        return cls(
            dataset_name=dataset_name,
            columns=columns,
            version=version,
            allow_extra_columns=allow_extra_columns,
        )

    @classmethod
    def from_dataframe(
        cls,
        df: pd.DataFrame,
        *,
        dataset_name: str,
        optional_columns: Iterable[str] | None = None,
        allow_extra_columns: bool = True,
        column_thresholds: dict[str, dict[str, float]] | None = None,
        version: str = "1.0",
    ) -> SchemaBaseline:
        """Create a baseline schema directly from a pandas DataFrame."""
        profile = profile_dataset(df)
        return cls.from_profile(
            profile,
            dataset_name=dataset_name,
            optional_columns=optional_columns,
            allow_extra_columns=allow_extra_columns,
            column_thresholds=column_thresholds,
            version=version,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize baseline schema to a plain JSON-serializable dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SchemaBaseline:
        """Deserialize a baseline schema from a dictionary."""
        try:
            raw_columns = data["columns"]
            if not isinstance(raw_columns, dict):
                raise SchemaError("'columns' must be a JSON object mapping column name to schema.")
            columns = {
                name: ColumnSchema(**col_data)
                for name, col_data in raw_columns.items()
            }
            return cls(
                dataset_name=data["dataset_name"],
                columns=columns,
                version=data.get("version", "1.0"),
                created_at_utc=data.get("created_at_utc", datetime.now(timezone.utc).isoformat()),
                allow_extra_columns=bool(data.get("allow_extra_columns", True)),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise SchemaError(f"Invalid baseline schema structure: {exc}") from exc

    def save(self, path: str | Path) -> Path:
        """Persist the baseline schema to disk as formatted JSON."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return target

    @classmethod
    def load(cls, path: str | Path) -> SchemaBaseline:
        """Load a baseline schema from a JSON file on disk."""
        target = Path(path)
        if not target.exists() or not target.is_file():
            raise SchemaError(f"Baseline schema file not found: {target}")
        try:
            payload = json.loads(target.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SchemaError(f"Invalid JSON in baseline schema '{target}': {exc}") from exc
        if not isinstance(payload, dict):
            raise SchemaError(f"Baseline schema '{target}' must contain a JSON object.")
        return cls.from_dict(payload)


def check_schema_drift(
    profile: DatasetProfile,
    baseline: SchemaBaseline,
) -> list[CheckResult]:
    """Compare a dataset profile against a baseline schema and report drift."""
    results: list[CheckResult] = []
    observed_cols = {col.name: col for col in profile.columns}
    expected_cols = baseline.columns

    # 1. Removed columns (missing from incoming dataset)
    for col_name, expected in expected_cols.items():
        if col_name not in observed_cols:
            if expected.required:
                results.append(
                    CheckResult(
                        check_name="schema_column_removed",
                        status=CheckStatus.FAILED,
                        severity=Severity.CRITICAL,
                        message=f"Required column '{col_name}' is missing from dataset.",
                        column=col_name,
                        observed=None,
                        threshold={"expected_dtype": expected.dtype, "required": True},
                    )
                )
            else:
                results.append(
                    CheckResult(
                        check_name="schema_column_removed",
                        status=CheckStatus.WARNING,
                        severity=Severity.WARNING,
                        message=f"Optional column '{col_name}' is missing from dataset.",
                        column=col_name,
                        observed=None,
                        threshold={"expected_dtype": expected.dtype, "required": False},
                    )
                )

    # 2. Added columns (present in incoming dataset, absent from baseline)
    for col_name, observed in observed_cols.items():
        if col_name not in expected_cols:
            if baseline.allow_extra_columns:
                status = CheckStatus.WARNING
                severity = Severity.WARNING
                message = (
                    f"Unexpected column '{col_name}' (dtype='{observed.dtype}') "
                    f"was added to dataset."
                )
            else:
                status = CheckStatus.FAILED
                severity = Severity.CRITICAL
                message = (
                    f"Unexpected column '{col_name}' (dtype='{observed.dtype}') "
                    f"is disallowed by baseline schema."
                )
            results.append(
                CheckResult(
                    check_name="schema_column_added",
                    status=status,
                    severity=severity,
                    message=message,
                    column=col_name,
                    observed=observed.dtype,
                    threshold={"allow_extra_columns": baseline.allow_extra_columns},
                )
            )

    # 3. Type changes on shared columns
    for col_name, expected in expected_cols.items():
        if col_name not in observed_cols:
            continue
        observed = observed_cols[col_name]
        if observed.inferred_kind != expected.inferred_kind:
            results.append(
                CheckResult(
                    check_name="schema_type_changed",
                    status=CheckStatus.FAILED,
                    severity=Severity.CRITICAL,
                    message=(
                        f"Column '{col_name}' changed logical type from "
                        f"'{expected.inferred_kind}' ({expected.dtype}) to "
                        f"'{observed.inferred_kind}' ({observed.dtype})."
                    ),
                    column=col_name,
                    observed={"dtype": observed.dtype, "kind": observed.inferred_kind},
                    threshold={"dtype": expected.dtype, "kind": expected.inferred_kind},
                )
            )
        elif observed.dtype != expected.dtype:
            results.append(
                CheckResult(
                    check_name="schema_type_changed",
                    status=CheckStatus.WARNING,
                    severity=Severity.WARNING,
                    message=(
                        f"Column '{col_name}' changed dtype from "
                        f"'{expected.dtype}' to '{observed.dtype}' "
                        f"(same logical kind: '{observed.inferred_kind}')."
                    ),
                    column=col_name,
                    observed={"dtype": observed.dtype, "kind": observed.inferred_kind},
                    threshold={"dtype": expected.dtype, "kind": expected.inferred_kind},
                )
            )

    if not results:
        results.append(
            CheckResult(
                check_name="schema_drift",
                status=CheckStatus.PASSED,
                severity=Severity.INFO,
                message=f"Dataset schema matches baseline '{baseline.dataset_name}' (v{baseline.version}).",
                observed=sorted(observed_cols.keys()),
                threshold=sorted(expected_cols.keys()),
            )
        )

    return results
