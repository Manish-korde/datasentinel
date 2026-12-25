import json
from pathlib import Path

import pandas as pd
import pytest

from backend.app.core import (
    CheckStatus,
    ColumnSchema,
    SchemaBaseline,
    SchemaError,
    Severity,
    ValidationConfig,
    run_quality_pipeline,
)
from backend.app.core.ingestion import load_csv
from backend.app.core.profiling import profile_dataset
from backend.app.core.validation import check_missing_values, check_schema_drift

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def _clean_baseline(**kwargs) -> SchemaBaseline:
    df = load_csv(FIXTURES / "clean_sales.csv")
    return SchemaBaseline.from_dataframe(df, dataset_name="daily_sales", **kwargs)


def test_column_schema_rejects_invalid_thresholds() -> None:
    with pytest.raises(ValueError):
        ColumnSchema(name="a", dtype="float64", inferred_kind="numeric", max_missing_ratio=1.5)
    with pytest.raises(ValueError):
        ColumnSchema(
            name="a",
            dtype="float64",
            inferred_kind="numeric",
            warn_missing_ratio=0.5,
            max_missing_ratio=0.2,
        )


def test_baseline_save_and_load_roundtrip(tmp_path: Path) -> None:
    baseline = _clean_baseline(
        optional_columns=["is_paid"],
        allow_extra_columns=False,
        column_thresholds={"amount": {"warn_missing_ratio": 0.02, "max_missing_ratio": 0.1}},
    )
    out = baseline.save(tmp_path / "schemas" / "daily_sales_v1.json")
    assert out.exists()

    loaded = SchemaBaseline.load(out)
    assert loaded.dataset_name == "daily_sales"
    assert loaded.version == "1.0"
    assert loaded.allow_extra_columns is False
    assert loaded.columns["is_paid"].required is False
    assert loaded.columns["amount"].required is True
    assert loaded.columns["amount"].warn_missing_ratio == 0.02
    assert loaded.columns["amount"].max_missing_ratio == 0.1


def test_baseline_load_errors(tmp_path: Path) -> None:
    with pytest.raises(SchemaError):
        SchemaBaseline.load(tmp_path / "missing.json")

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(SchemaError):
        SchemaBaseline.load(bad_json)

    missing_keys = tmp_path / "incomplete.json"
    missing_keys.write_text(json.dumps({"version": "1.0"}), encoding="utf-8")
    with pytest.raises(SchemaError):
        SchemaBaseline.load(missing_keys)


def test_matching_schema_passes() -> None:
    baseline = _clean_baseline()
    profile = profile_dataset(load_csv(FIXTURES / "clean_sales.csv"))
    results = check_schema_drift(profile, baseline)
    assert len(results) == 1
    assert results[0].check_name == "schema_drift"
    assert results[0].status == CheckStatus.PASSED
    assert results[0].severity == Severity.INFO


def test_added_column_warning_when_allowed() -> None:
    baseline = _clean_baseline(allow_extra_columns=True)
    profile = profile_dataset(load_csv(FIXTURES / "schema_added_col.csv"))
    results = check_schema_drift(profile, baseline)
    assert len(results) == 1
    assert results[0].check_name == "schema_column_added"
    assert results[0].column == "coupon_code"
    assert results[0].status == CheckStatus.WARNING
    assert results[0].severity == Severity.WARNING


def test_added_column_fails_when_disallowed() -> None:
    baseline = _clean_baseline(allow_extra_columns=False)
    profile = profile_dataset(load_csv(FIXTURES / "schema_added_col.csv"))
    results = check_schema_drift(profile, baseline)
    assert len(results) == 1
    assert results[0].check_name == "schema_column_added"
    assert results[0].status == CheckStatus.FAILED
    assert results[0].severity == Severity.CRITICAL


def test_removed_required_column_fails() -> None:
    baseline = _clean_baseline()
    profile = profile_dataset(load_csv(FIXTURES / "schema_removed_col.csv"))
    results = check_schema_drift(profile, baseline)
    assert len(results) == 1
    assert results[0].check_name == "schema_column_removed"
    assert results[0].column == "amount"
    assert results[0].status == CheckStatus.FAILED
    assert results[0].severity == Severity.CRITICAL


def test_removed_optional_column_warns() -> None:
    baseline = _clean_baseline(optional_columns=["amount"])
    profile = profile_dataset(load_csv(FIXTURES / "schema_removed_col.csv"))
    results = check_schema_drift(profile, baseline)
    assert len(results) == 1
    assert results[0].check_name == "schema_column_removed"
    assert results[0].column == "amount"
    assert results[0].status == CheckStatus.WARNING
    assert results[0].severity == Severity.WARNING


def test_logical_type_change_fails() -> None:
    baseline = _clean_baseline()
    profile = profile_dataset(load_csv(FIXTURES / "schema_type_changed.csv"))
    results = check_schema_drift(profile, baseline)
    assert len(results) == 1
    assert results[0].check_name == "schema_type_changed"
    assert results[0].column == "amount"
    assert results[0].status == CheckStatus.FAILED
    assert results[0].severity == Severity.CRITICAL


def test_physical_dtype_change_same_kind_warns() -> None:
    baseline = SchemaBaseline.from_dataframe(
        pd.DataFrame({"order_id": [1, 2, 3]}),
        dataset_name="orders",
    )
    incoming = pd.DataFrame({"order_id": [1.0, 2.0, 3.0]})
    results = check_schema_drift(profile_dataset(incoming), baseline)
    assert len(results) == 1
    assert results[0].check_name == "schema_type_changed"
    assert results[0].column == "order_id"
    assert results[0].status == CheckStatus.WARNING
    assert results[0].severity == Severity.WARNING


def test_per_column_missing_threshold_override() -> None:
    df = pd.DataFrame({"strict_col": [1.0, None, 3.0, 4.0], "lenient_col": [1.0, None, 3.0, 4.0]})
    baseline = SchemaBaseline.from_dataframe(
        df,
        dataset_name="overrides",
        column_thresholds={"lenient_col": {"warn_missing_ratio": 0.3, "max_missing_ratio": 0.5}},
    )
    config = ValidationConfig(warn_missing_ratio=0.05, max_missing_ratio=0.1)
    results = {r.column: r for r in check_missing_values(profile_dataset(df), config, baseline=baseline)}

    assert results["strict_col"].status == CheckStatus.FAILED
    assert results["lenient_col"].status == CheckStatus.PASSED


def test_pipeline_with_baseline_is_json_serializable() -> None:
    baseline = _clean_baseline()
    report = run_quality_pipeline(FIXTURES / "schema_type_changed.csv", baseline=baseline)
    assert report.status == CheckStatus.FAILED
    assert report.summary["failed"] >= 1

    payload = json.loads(json.dumps(report.to_dict()))
    assert payload["status"] == "failed"
    assert any(c["check_name"] == "schema_type_changed" for c in payload["checks"])


def test_pipeline_with_clean_baseline_passes() -> None:
    baseline = _clean_baseline()
    report = run_quality_pipeline(FIXTURES / "clean_sales.csv", baseline=baseline)
    assert report.status == CheckStatus.PASSED
    assert any(c.check_name == "schema_drift" for c in report.checks)


def test_pipeline_with_added_column_warns_overall() -> None:
    baseline = _clean_baseline(allow_extra_columns=True)
    report = run_quality_pipeline(FIXTURES / "schema_added_col.csv", baseline=baseline)
    assert report.status == CheckStatus.WARNING
    assert report.summary["warning"] == 1
    assert report.summary["failed"] == 0
