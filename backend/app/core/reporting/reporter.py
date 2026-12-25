"""Pipeline execution orchestrator and JSON report writer."""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.app.core.drift.detector import DriftConfig, detect_drift
from backend.app.core.ingestion.csv_loader import IngestionError, load_csv
from backend.app.core.models import (
    CheckResult,
    CheckStatus,
    ExecutionReport,
    ValidationConfig,
)
from backend.app.core.profiling.profiler import profile_dataset
from backend.app.core.validation.quality_checks import run_quality_checks
from backend.app.core.validation.schema import SchemaBaseline


def _compute_overall_status(checks: list[CheckResult], errors: list[str]) -> CheckStatus:
    if errors:
        return CheckStatus.FAILED
    statuses = {check.status for check in checks}
    if CheckStatus.FAILED in statuses:
        return CheckStatus.FAILED
    if CheckStatus.WARNING in statuses:
        return CheckStatus.WARNING
    return CheckStatus.PASSED


def _build_summary(checks: list[CheckResult], errors: list[str]) -> dict[str, int]:
    return {
        "total_checks": len(checks),
        "passed": sum(1 for c in checks if c.status == CheckStatus.PASSED),
        "warning": sum(1 for c in checks if c.status == CheckStatus.WARNING),
        "failed": sum(1 for c in checks if c.status == CheckStatus.FAILED),
        "errors": len(errors),
    }


def run_quality_pipeline(
    source_path: str | Path,
    *,
    dataset_name: str | None = None,
    config: ValidationConfig | None = None,
    baseline: SchemaBaseline | None = None,
    reference_path: str | Path | None = None,
    drift_config: DriftConfig | None = None,
    delimiter: str = ",",
    encoding: str | None = None,
) -> ExecutionReport:
    """Ingest a CSV dataset, profile it, run quality checks, and return a report.

    Ingestion failures are captured cleanly in the returned ``ExecutionReport``
    with ``status=CheckStatus.FAILED`` and details in ``errors``.
    """
    start = time.perf_counter()
    path = Path(source_path)
    resolved_name = dataset_name or path.stem
    execution_id = str(uuid.uuid4())
    timestamp_utc = datetime.now(timezone.utc).isoformat()
    effective_config = config or ValidationConfig()

    errors: list[str] = []
    profile = None
    checks: list[CheckResult] = []

    try:
        df = load_csv(path, encoding=encoding, delimiter=delimiter)
        profile = profile_dataset(df)
        checks = run_quality_checks(profile, effective_config, baseline=baseline)
        if reference_path is not None:
            reference_df = load_csv(reference_path, encoding=encoding, delimiter=delimiter)
            checks.extend(detect_drift(reference_df, df, config=drift_config))
    except IngestionError as exc:
        errors.append(str(exc))

    duration_ms = round((time.perf_counter() - start) * 1000, 3)
    status = _compute_overall_status(checks, errors)
    summary = _build_summary(checks, errors)

    return ExecutionReport(
        execution_id=execution_id,
        dataset_name=resolved_name,
        source_path=str(path),
        timestamp_utc=timestamp_utc,
        status=status,
        duration_ms=duration_ms,
        profile=profile,
        checks=checks,
        summary=summary,
        errors=errors,
    )


def write_json_report(report: ExecutionReport, output_path: str | Path) -> Path:
    """Write an ExecutionReport to disk as pretty-printed JSON."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    return target
