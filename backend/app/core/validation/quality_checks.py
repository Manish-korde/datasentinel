"""Core data quality checks: row count, missing values, and duplicates."""

from __future__ import annotations

from backend.app.core.models import (
    CheckResult,
    CheckStatus,
    DatasetProfile,
    Severity,
    ValidationConfig,
)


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
) -> list[CheckResult]:
    """Validate missing value ratio for every column."""
    results: list[CheckResult] = []
    for col in profile.columns:
        ratio = col.null_ratio
        if ratio > config.max_missing_ratio:
            status = CheckStatus.FAILED
            severity = Severity.CRITICAL
            message = (
                f"Column '{col.name}' missing ratio {ratio:.2%} exceeds "
                f"failure threshold {config.max_missing_ratio:.2%}."
            )
        elif ratio > config.warn_missing_ratio:
            status = CheckStatus.WARNING
            severity = Severity.WARNING
            message = (
                f"Column '{col.name}' missing ratio {ratio:.2%} exceeds "
                f"warning threshold {config.warn_missing_ratio:.2%}."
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
                    "warn": config.warn_missing_ratio,
                    "fail": config.max_missing_ratio,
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
) -> list[CheckResult]:
    """Run all Phase 1 quality checks against a dataset profile."""
    effective_config = config or ValidationConfig()
    results: list[CheckResult] = [check_row_count(profile, effective_config)]
    results.extend(check_missing_values(profile, effective_config))
    results.append(check_duplicates(profile, effective_config))
    return results
