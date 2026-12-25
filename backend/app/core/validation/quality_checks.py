"""Core data quality checks: schema drift, row count, missing values, and duplicates."""

from __future__ import annotations

from backend.app.core.models import (
    CheckResult,
    CheckStatus,
    DatasetProfile,
    Severity,
    ValidationConfig,
)
from backend.app.core.validation.schema import SchemaBaseline, check_schema_drift


def check_row_count(profile: DatasetProfile, config: ValidationConfig) -> CheckResult:
    """Validate dataset row count against configured min/max bounds."""
    count = profile.row_count
    if count < config.min_row_count:
        return CheckResult(
            check_name="row_count",
            status=CheckStatus.FAILED,
            severity=Severity.CRITICAL,
            message=f"Row count {count} is below minimum required {config.min_row_count}.",
            observed=count,
            threshold={"min": config.min_row_count, "max": config.max_row_count},
        )

    if config.max_row_count is not None and count > config.max_row_count:
        return CheckResult(
            check_name="row_count",
            status=CheckStatus.FAILED,
            severity=Severity.CRITICAL,
            message=f"Row count {count} exceeds maximum allowed {config.max_row_count}.",
            observed=count,
            threshold={"min": config.min_row_count, "max": config.max_row_count},
        )

    return CheckResult(
        check_name="row_count",
        status=CheckStatus.PASSED,
        severity=Severity.INFO,
        message=f"Row count {count} is within expected bounds.",
        observed=count,
        threshold={"min": config.min_row_count, "max": config.max_row_count},
    )


def check_missing_values(
    profile: DatasetProfile,
    config: ValidationConfig,
    baseline: SchemaBaseline | None = None,
) -> list[CheckResult]:
    """Validate missing value ratio for every column.

    If ``baseline`` defines per-column missing-ratio overrides for a column,
    those override the global ``config`` thresholds for that column.
    """
    results: list[CheckResult] = []
    for col in profile.columns:
        ratio = col.null_ratio
        warn_threshold = config.warn_missing_ratio
        fail_threshold = config.max_missing_ratio

        if baseline is not None and col.name in baseline.columns:
            col_schema = baseline.columns[col.name]
            if col_schema.warn_missing_ratio is not None:
                warn_threshold = col_schema.warn_missing_ratio
            if col_schema.max_missing_ratio is not None:
                fail_threshold = col_schema.max_missing_ratio
            # Ensure warn <= fail when only one side is overridden.
            if warn_threshold > fail_threshold:
                warn_threshold = fail_threshold

        if ratio > fail_threshold:
            status = CheckStatus.FAILED
            severity = Severity.CRITICAL
            message = (
                f"Column '{col.name}' missing ratio {ratio:.2%} exceeds "
                f"failure threshold {fail_threshold:.2%}."
            )
        elif ratio > warn_threshold:
            status = CheckStatus.WARNING
            severity = Severity.WARNING
            message = (
                f"Column '{col.name}' missing ratio {ratio:.2%} exceeds "
                f"warning threshold {warn_threshold:.2%}."
            )
        else:
            status = CheckStatus.PASSED
            severity = Severity.INFO
            message = f"Column '{col.name}' missing ratio {ratio:.2%} is acceptable."

        results.append(
            CheckResult(
                check_name="missing_value_ratio",
                status=status,
                severity=severity,
                message=message,
                column=col.name,
                observed=ratio,
                threshold={
                    "warn": warn_threshold,
                    "fail": fail_threshold,
                },
            )
        )
    return results


def check_duplicates(profile: DatasetProfile, config: ValidationConfig) -> CheckResult:
    """Validate duplicate row ratio against configured thresholds."""
    ratio = profile.duplicate_row_ratio
    if ratio > config.max_duplicate_ratio:
        status = CheckStatus.FAILED
        severity = Severity.CRITICAL
        message = (
            f"Duplicate row ratio {ratio:.2%} ({profile.duplicate_row_count} rows) "
            f"exceeds failure threshold {config.max_duplicate_ratio:.2%}."
        )
    elif ratio > config.warn_duplicate_ratio:
        status = CheckStatus.WARNING
        severity = Severity.WARNING
        message = (
            f"Duplicate row ratio {ratio:.2%} ({profile.duplicate_row_count} rows) "
            f"exceeds warning threshold {config.warn_duplicate_ratio:.2%}."
        )
    else:
        status = CheckStatus.PASSED
        severity = Severity.INFO
        message = (
            f"Duplicate row ratio {ratio:.2%} ({profile.duplicate_row_count} rows) "
            f"is acceptable."
        )

    return CheckResult(
        check_name="duplicate_row_ratio",
        status=status,
        severity=severity,
        message=message,
        observed=ratio,
        threshold={
            "warn": config.warn_duplicate_ratio,
            "fail": config.max_duplicate_ratio,
        },
    )


def run_quality_checks(
    profile: DatasetProfile,
    config: ValidationConfig | None = None,
    baseline: SchemaBaseline | None = None,
) -> list[CheckResult]:
    """Run all core quality checks (and optional schema drift checks) on a profile."""
    effective_config = config or ValidationConfig()
    results: list[CheckResult] = []
    if baseline is not None:
        results.extend(check_schema_drift(profile, baseline))
    results.append(check_row_count(profile, effective_config))
    results.extend(check_missing_values(profile, effective_config, baseline=baseline))
    results.append(check_duplicates(profile, effective_config))
    return results
