"""Schema inspection and basic statistical profiling."""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

from backend.app.core.models import ColumnProfile, DatasetProfile


def _clean_float(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None
    result = float(value)
    if math.isnan(result) or math.isinf(result):
        return None
    return round(result, 6)


def _infer_kind(series: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    return "categorical"


def profile_column(series: pd.Series) -> ColumnProfile:
    """Compute schema metadata and basic statistics for a single column."""
    total = len(series)
    null_count = int(series.isna().sum())
    non_null_count = int(total - null_count)
    null_ratio = round(null_count / total, 6) if total > 0 else 0.0
    unique_count = int(series.nunique(dropna=True))
    kind = _infer_kind(series)

    stats: dict[str, Any] = {}
    non_null = series.dropna()

    if kind == "numeric" and not non_null.empty:
        stats = {
            "min": _clean_float(non_null.min()),
            "max": _clean_float(non_null.max()),
            "mean": _clean_float(non_null.mean()),
            "std": _clean_float(non_null.std(ddof=1)) if len(non_null) > 1 else 0.0,
            "median": _clean_float(non_null.median()),
            "q25": _clean_float(non_null.quantile(0.25)),
            "q75": _clean_float(non_null.quantile(0.75)),
        }
    elif kind == "boolean" and not non_null.empty:
        true_count = int(non_null.sum())
        false_count = int(len(non_null) - true_count)
        stats = {
            "true_count": true_count,
            "false_count": false_count,
        }
    elif kind == "categorical" and not non_null.empty:
        top_values = non_null.astype(str).value_counts().head(5)
        stats = {
            "top_values": {str(k): int(v) for k, v in top_values.items()},
        }
    elif kind == "datetime" and not non_null.empty:
        stats = {
            "min": str(non_null.min()),
            "max": str(non_null.max()),
        }

    return ColumnProfile(
        name=str(series.name),
        dtype=str(series.dtype),
        inferred_kind=kind,
        non_null_count=non_null_count,
        null_count=null_count,
        null_ratio=null_ratio,
        unique_count=unique_count,
        stats=stats,
    )


def profile_dataset(df: pd.DataFrame) -> DatasetProfile:
    """Profile all columns and dataset-level counts/duplicates."""
    row_count = int(len(df))
    column_count = int(len(df.columns))
    duplicate_row_count = int(df.duplicated().sum()) if row_count > 0 else 0
    duplicate_row_ratio = round(duplicate_row_count / row_count, 6) if row_count > 0 else 0.0

    columns = [profile_column(df[col]) for col in df.columns]

    return DatasetProfile(
        row_count=row_count,
        column_count=column_count,
        duplicate_row_count=duplicate_row_count,
        duplicate_row_ratio=duplicate_row_ratio,
        columns=columns,
    )
