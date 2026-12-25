"""Statistical distribution drift detection (KS-test, PSI, and Z-score).

Framework-independent module using only NumPy, Pandas, and SciPy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

from backend.app.core.models import CheckResult, CheckStatus, Severity

_EPSILON = 1e-6


@dataclass(frozen=True)
class DriftConfig:
    """Thresholds controlling statistical drift sensitivity."""

    ks_alpha: float = 0.05
    ks_warn_stat: float = 0.1
    ks_fail_stat: float = 0.25
    psi_warn_threshold: float = 0.1
    psi_fail_threshold: float = 0.25
    zscore_warn_threshold: float = 2.0
    zscore_fail_threshold: float = 3.0
    min_sample_size: int = 20
    psi_bins: int = 10
    include_categorical: bool = True

    def __post_init__(self) -> None:
        if not 0.0 < self.ks_alpha < 1.0:
            raise ValueError("ks_alpha must satisfy 0 < ks_alpha < 1.")
        if not 0.0 <= self.ks_warn_stat <= self.ks_fail_stat <= 1.0:
            raise ValueError("ks stats must satisfy 0 <= ks_warn_stat <= ks_fail_stat <= 1.")
        if not 0.0 <= self.psi_warn_threshold <= self.psi_fail_threshold:
            raise ValueError("PSI thresholds must satisfy 0 <= warn <= fail.")
        if not 0.0 <= self.zscore_warn_threshold <= self.zscore_fail_threshold:
            raise ValueError("Z-score thresholds must satisfy 0 <= warn <= fail.")
        if self.min_sample_size < 2:
            raise ValueError("min_sample_size must be >= 2.")
        if self.psi_bins < 2:
            raise ValueError("psi_bins must be >= 2.")


def _round_float(value: float) -> float:
    return round(float(value), 6)


def compute_ks_test(reference: pd.Series, current: pd.Series) -> tuple[float, float]:
    """Run a two-sample Kolmogorov-Smirnov test on two numeric series."""
    ref_vals = reference.dropna().to_numpy(dtype=float)
    cur_vals = current.dropna().to_numpy(dtype=float)
    result = ks_2samp(ref_vals, cur_vals)
    return _round_float(result.statistic), _round_float(result.pvalue)


def compute_numeric_psi(
    reference: pd.Series,
    current: pd.Series,
    *,
    bins: int = 10,
) -> float:
    """Compute Population Stability Index (PSI) using reference quantile bins.

    Uses epsilon smoothing so empty bins never produce division-by-zero or log(0).
    """
    ref_vals = reference.dropna().to_numpy(dtype=float)
    cur_vals = current.dropna().to_numpy(dtype=float)

    quantiles = np.linspace(0.0, 1.0, bins + 1)
    edges = np.unique(np.quantile(ref_vals, quantiles))

    # Constant reference column: only flag drift if current contains distinct values.
    if len(edges) < 2:
        ref_const = edges[0]
        all_match = bool(np.allclose(cur_vals, ref_const))
        return 0.0 if all_match else _round_float(1.0)

    # Extend outer edges to -inf/+inf so out-of-range current values are captured.
    edges[0] = -np.inf
    edges[-1] = np.inf

    ref_counts, _ = np.histogram(ref_vals, bins=edges)
    cur_counts, _ = np.histogram(cur_vals, bins=edges)

    ref_props = np.maximum(ref_counts / len(ref_vals), _EPSILON)
    cur_props = np.maximum(cur_counts / len(cur_vals), _EPSILON)

    # Renormalize after clipping so proportions still sum to 1.
    ref_props = ref_props / ref_props.sum()
    cur_props = cur_props / cur_props.sum()

    psi = float(np.sum((cur_props - ref_props) * np.log(cur_props / ref_props)))
    return _round_float(max(psi, 0.0))


def compute_categorical_psi(reference: pd.Series, current: pd.Series) -> float:
    """Compute Population Stability Index (PSI) for categorical distributions."""
    ref_counts = reference.dropna().astype(str).value_counts(normalize=True)
    cur_counts = current.dropna().astype(str).value_counts(normalize=True)
    categories = sorted(set(ref_counts.index).union(set(cur_counts.index)))

    ref_props = np.array([max(float(ref_counts.get(cat, 0.0)), _EPSILON) for cat in categories])
    cur_props = np.array([max(float(cur_counts.get(cat, 0.0)), _EPSILON) for cat in categories])

    ref_props = ref_props / ref_props.sum()
    cur_props = cur_props / cur_props.sum()

    psi = float(np.sum((cur_props - ref_props) * np.log(cur_props / ref_props)))
    return _round_float(max(psi, 0.0))


def compute_mean_zscore(reference: pd.Series, current: pd.Series) -> float | None:
    """Compute absolute mean shift expressed in reference standard-deviation units."""
    ref_vals = reference.dropna().to_numpy(dtype=float)
    cur_vals = current.dropna().to_numpy(dtype=float)

    ref_std = float(np.std(ref_vals, ddof=1)) if len(ref_vals) > 1 else 0.0
    if ref_std == 0.0 or math.isnan(ref_std):
        return None

    ref_mean = float(np.mean(ref_vals))
    cur_mean = float(np.mean(cur_vals))
    return _round_float(abs(cur_mean - ref_mean) / ref_std)


def _is_numeric_non_bool(series: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)


def _is_categorical(series: pd.Series) -> bool:
    return (
        not pd.api.types.is_numeric_dtype(series)
        and not pd.api.types.is_bool_dtype(series)
        and not pd.api.types.is_datetime64_any_dtype(series)
    )


def _evaluate_numeric_column(
    col_name: str,
    ref_col: pd.Series,
    cur_col: pd.Series,
    config: DriftConfig,
) -> list[CheckResult]:
    ref_n = int(ref_col.dropna().shape[0])
    cur_n = int(cur_col.dropna().shape[0])
    if ref_n < config.min_sample_size or cur_n < config.min_sample_size:
        return [
            CheckResult(
                check_name="drift_skipped",
                status=CheckStatus.PASSED,
                severity=Severity.INFO,
                message=(
                    f"Drift checks skipped for '{col_name}': insufficient samples "
                    f"(reference={ref_n}, current={cur_n}, min={config.min_sample_size})."
                ),
                column=col_name,
                observed={"reference_count": ref_n, "current_count": cur_n},
                threshold={"min_sample_size": config.min_sample_size},
            )
        ]

    results: list[CheckResult] = []

    # 1. Two-sample KS-test
    ks_stat, p_value = compute_ks_test(ref_col, cur_col)
    if p_value < config.ks_alpha and ks_stat >= config.ks_fail_stat:
        ks_status = CheckStatus.FAILED
        ks_severity = Severity.CRITICAL
        ks_msg = (
            f"Column '{col_name}' shows significant distribution drift "
            f"(KS={ks_stat:.4f}, p={p_value:.4g})."
        )
    elif p_value < config.ks_alpha and ks_stat >= config.ks_warn_stat:
        ks_status = CheckStatus.WARNING
        ks_severity = Severity.WARNING
        ks_msg = (
            f"Column '{col_name}' shows moderate distribution drift "
            f"(KS={ks_stat:.4f}, p={p_value:.4g})."
        )
    else:
        ks_status = CheckStatus.PASSED
        ks_severity = Severity.INFO
        ks_msg = (
            f"Column '{col_name}' KS-test shows no significant drift "
            f"(KS={ks_stat:.4f}, p={p_value:.4g})."
        )
    results.append(
        CheckResult(
            check_name="drift_ks_test",
            status=ks_status,
            severity=ks_severity,
            message=ks_msg,
            column=col_name,
            observed={"statistic": ks_stat, "p_value": p_value},
            threshold={
                "alpha": config.ks_alpha,
                "warn_stat": config.ks_warn_stat,
                "fail_stat": config.ks_fail_stat,
            },
        )
    )

    # 2. Population Stability Index (PSI)
    psi = compute_numeric_psi(ref_col, cur_col, bins=config.psi_bins)
    if psi >= config.psi_fail_threshold:
        psi_status = CheckStatus.FAILED
        psi_severity = Severity.CRITICAL
        psi_msg = (
            f"Column '{col_name}' PSI {psi:.4f} exceeds failure threshold "
            f"{config.psi_fail_threshold:.2f}."
        )
    elif psi >= config.psi_warn_threshold:
        psi_status = CheckStatus.WARNING
        psi_severity = Severity.WARNING
        psi_msg = (
            f"Column '{col_name}' PSI {psi:.4f} exceeds warning threshold "
            f"{config.psi_warn_threshold:.2f}."
        )
    else:
        psi_status = CheckStatus.PASSED
        psi_severity = Severity.INFO
        psi_msg = f"Column '{col_name}' PSI {psi:.4f} indicates a stable distribution."

    results.append(
        CheckResult(
            check_name="drift_psi",
            status=psi_status,
            severity=psi_severity,
            message=psi_msg,
            column=col_name,
            observed=psi,
            threshold={"warn": config.psi_warn_threshold, "fail": config.psi_fail_threshold},
        )
    )

    # 3. Mean shift Z-score (skipped when reference has zero variance)
    zscore = compute_mean_zscore(ref_col, cur_col)
    if zscore is not None:
        if zscore >= config.zscore_fail_threshold:
            z_status = CheckStatus.FAILED
            z_severity = Severity.CRITICAL
            z_msg = (
                f"Column '{col_name}' mean shifted by {zscore:.2f} std devs "
                f"(fail threshold {config.zscore_fail_threshold:.2f})."
            )
        elif zscore >= config.zscore_warn_threshold:
            z_status = CheckStatus.WARNING
            z_severity = Severity.WARNING
            z_msg = (
                f"Column '{col_name}' mean shifted by {zscore:.2f} std devs "
                f"(warn threshold {config.zscore_warn_threshold:.2f})."
            )
        else:
            z_status = CheckStatus.PASSED
            z_severity = Severity.INFO
            z_msg = f"Column '{col_name}' mean shift ({zscore:.2f} std devs) is stable."

        results.append(
            CheckResult(
                check_name="drift_zscore",
                status=z_status,
                severity=z_severity,
                message=z_msg,
                column=col_name,
                observed=zscore,
                threshold={
                    "warn": config.zscore_warn_threshold,
                    "fail": config.zscore_fail_threshold,
                },
            )
        )

    return results


def _evaluate_categorical_column(
    col_name: str,
    ref_col: pd.Series,
    cur_col: pd.Series,
    config: DriftConfig,
) -> list[CheckResult]:
    ref_n = int(ref_col.dropna().shape[0])
    cur_n = int(cur_col.dropna().shape[0])
    if ref_n < config.min_sample_size or cur_n < config.min_sample_size:
        return [
            CheckResult(
                check_name="drift_skipped",
                status=CheckStatus.PASSED,
                severity=Severity.INFO,
                message=(
                    f"Categorical drift skipped for '{col_name}': insufficient samples "
                    f"(reference={ref_n}, current={cur_n}, min={config.min_sample_size})."
                ),
                column=col_name,
                observed={"reference_count": ref_n, "current_count": cur_n},
                threshold={"min_sample_size": config.min_sample_size},
            )
        ]

    psi = compute_categorical_psi(ref_col, cur_col)
    if psi >= config.psi_fail_threshold:
        status = CheckStatus.FAILED
        severity = Severity.CRITICAL
        message = (
            f"Categorical column '{col_name}' PSI {psi:.4f} exceeds failure threshold "
            f"{config.psi_fail_threshold:.2f}."
        )
    elif psi >= config.psi_warn_threshold:
        status = CheckStatus.WARNING
        severity = Severity.WARNING
        message = (
            f"Categorical column '{col_name}' PSI {psi:.4f} exceeds warning threshold "
            f"{config.psi_warn_threshold:.2f}."
        )
    else:
        status = CheckStatus.PASSED
        severity = Severity.INFO
        message = f"Categorical column '{col_name}' PSI {psi:.4f} is stable."

    return [
        CheckResult(
            check_name="drift_categorical_psi",
            status=status,
            severity=severity,
            message=message,
            column=col_name,
            observed=psi,
            threshold={"warn": config.psi_warn_threshold, "fail": config.psi_fail_threshold},
        )
    ]


def detect_drift(
    reference_df: pd.DataFrame,
    current_df: pd.DataFrame,
    config: DriftConfig | None = None,
    columns: Iterable[str] | None = None,
) -> list[CheckResult]:
    """Compare ``current_df`` against ``reference_df`` and return drift CheckResults.

    Only compares columns present in both DataFrames with compatible types
    (numeric vs. numeric, categorical vs. categorical).
    """
    effective_config = config or DriftConfig()
    shared = [col for col in reference_df.columns if col in current_df.columns]
    if columns is not None:
        selected = set(columns)
        shared = [col for col in shared if col in selected]

    results: list[CheckResult] = []
    for col in shared:
        ref_col = reference_df[col]
        cur_col = current_df[col]

        if _is_numeric_non_bool(ref_col) and _is_numeric_non_bool(cur_col):
            results.extend(_evaluate_numeric_column(str(col), ref_col, cur_col, effective_config))
        elif effective_config.include_categorical and _is_categorical(ref_col) and _is_categorical(cur_col):
            results.extend(
                _evaluate_categorical_column(str(col), ref_col, cur_col, effective_config)
            )

    return results
