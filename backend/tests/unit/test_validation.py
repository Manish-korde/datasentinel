import pandas as pd
import pytest

from backend.app.core.models import CheckStatus, Severity, ValidationConfig
from backend.app.core.profiling import profile_dataset
from backend.app.core.validation import (
    check_duplicates,
    check_missing_values,
    check_row_count,
    run_quality_checks,
)


def test_validation_config_rejects_invalid_thresholds() -> None:
    with pytest.raises(ValueError):
        ValidationConfig(warn_missing_ratio=0.5, max_missing_ratio=0.2)
    with pytest.raises(ValueError):
        ValidationConfig(min_row_count=10, max_row_count=5)


def test_row_count_bounds() -> None:
    profile = profile_dataset(pd.DataFrame({"a": [1, 2]}))
    assert check_row_count(profile, ValidationConfig(min_row_count=1)).status == CheckStatus.PASSED
    assert check_row_count(profile, ValidationConfig(min_row_count=5)).status == CheckStatus.FAILED
    assert (
        check_row_count(profile, ValidationConfig(min_row_count=1, max_row_count=1)).status
        == CheckStatus.FAILED
    )


def test_missing_value_thresholds() -> None:
    df = pd.DataFrame({"ok": [1, 2, 3, 4], "warn": [1, None, 3, 4], "fail": [None, None, 3, 4]})
    profile = profile_dataset(df)
    config = ValidationConfig(warn_missing_ratio=0.1, max_missing_ratio=0.4)
    results = {r.column: r for r in check_missing_values(profile, config)}

    assert results["ok"].status == CheckStatus.PASSED
    assert results["warn"].status == CheckStatus.WARNING
    assert results["warn"].severity == Severity.WARNING
    assert results["fail"].status == CheckStatus.FAILED
    assert results["fail"].severity == Severity.CRITICAL


def test_duplicate_thresholds() -> None:
    df = pd.DataFrame({"a": [1, 1, 2, 3]})  # 25% duplicates
    profile = profile_dataset(df)
    assert check_duplicates(profile, ValidationConfig(max_duplicate_ratio=0.1)).status == CheckStatus.FAILED
    assert (
        check_duplicates(profile, ValidationConfig(warn_duplicate_ratio=0.1, max_duplicate_ratio=0.5)).status
        == CheckStatus.WARNING
    )
    assert (
        check_duplicates(profile, ValidationConfig(warn_duplicate_ratio=0.3, max_duplicate_ratio=0.5)).status
        == CheckStatus.PASSED
    )


def test_run_quality_checks_counts() -> None:
    df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
    profile = profile_dataset(df)
    checks = run_quality_checks(profile)
    # 1 row_count + 2 column missing checks + 1 duplicate check
    assert len(checks) == 4
    assert all(c.status == CheckStatus.PASSED for c in checks)
