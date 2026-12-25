import json
from pathlib import Path

from backend.app.core import CheckStatus, ValidationConfig, run_quality_pipeline
from backend.app.core.reporting import write_json_report

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def test_pipeline_report_clean_dataset() -> None:
    report = run_quality_pipeline(FIXTURES / "clean_sales.csv", dataset_name="daily_sales")
    assert report.dataset_name == "daily_sales"
    assert report.status == CheckStatus.PASSED
    assert report.profile is not None
    assert report.profile.row_count == 10
    assert report.summary["failed"] == 0
    assert report.summary["errors"] == 0

    serialized = json.dumps(report.to_dict())
    parsed = json.loads(serialized)
    assert parsed["status"] == "passed"


def test_pipeline_report_messy_dataset() -> None:
    report = run_quality_pipeline(
        FIXTURES / "messy_sales.csv",
        config=ValidationConfig(max_missing_ratio=0.05, max_duplicate_ratio=0.02),
    )
    assert report.status == CheckStatus.FAILED
    assert report.summary["failed"] >= 1
    failed_checks = [c for c in report.checks if c.status == CheckStatus.FAILED]
    assert any(c.check_name == "missing_value_ratio" for c in failed_checks)
    assert any(c.check_name == "duplicate_row_ratio" for c in failed_checks)


def test_pipeline_report_captures_ingestion_error() -> None:
    report = run_quality_pipeline(FIXTURES / "empty.csv")
    assert report.status == CheckStatus.FAILED
    assert report.profile is None
    assert report.checks == []
    assert report.summary["errors"] == 1
    assert len(report.errors) == 1


def test_write_json_report(tmp_path: Path) -> None:
    report = run_quality_pipeline(FIXTURES / "clean_sales.csv")
    out = write_json_report(report, tmp_path / "out" / "report.json")
    assert out.exists()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["execution_id"] == report.execution_id
    assert data["status"] == "passed"
