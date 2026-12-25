import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from backend.app.core import (
    CheckStatus,
    DriftConfig,
    Severity,
    detect_drift,
    run_quality_pipeline,
)
from backend.app.core.drift import (
    compute_categorical_psi,
    compute_ks_test,
    compute_mean_zscore,
    compute_numeric_psi,
)


def test_drift_config_rejects_invalid_thresholds() -> None:
    with pytest.raises(ValueError):
        DriftConfig(ks_alpha=1.5)
    with pytest.raises(ValueError):
        DriftConfig(ks_warn_stat=0.4, ks_fail_stat=0.2)
    with pytest.raises(ValueError):
        DriftConfig(psi_warn_threshold=0.5, psi_fail_threshold=0.1)
    with pytest.raises(ValueError):
        DriftConfig(zscore_warn_threshold=4.0, zscore_fail_threshold=2.0)
    with pytest.raises(ValueError):
        DriftConfig(min_sample_size=1)
    with pytest.raises(ValueError):
        DriftConfig(psi_bins=1)


def test_ks_test_stable_vs_shifted() -> None:
    rng = np.random.default_rng(42)
    ref = pd.Series(rng.normal(100, 15, size=500))
    same = pd.Series(rng.normal(100, 15, size=500))
    shifted = pd.Series(rng.normal(130, 15, size=500))

    stat_same, p_same = compute_ks_test(ref, same)
    stat_shift, p_shift = compute_ks_test(ref, shifted)

    assert p_same > 0.05
    assert stat_same < 0.1
    assert p_shift < 1e-10
    assert stat_shift > 0.5


def test_numeric_psi_stable_shifted_and_constant() -> None:
    rng = np.random.default_rng(7)
    ref = pd.Series(rng.normal(50, 10, size=500))
    same = pd.Series(rng.normal(50, 10, size=500))
    shifted = pd.Series(rng.normal(75, 10, size=500))

    assert compute_numeric_psi(ref, same) < 0.1
    assert compute_numeric_psi(ref, shifted) > 0.25

    const_ref = pd.Series([5.0] * 100)
    const_same = pd.Series([5.0] * 100)
    const_diff = pd.Series([6.0] * 100)
    assert compute_numeric_psi(const_ref, const_same) == 0.0
    assert compute_numeric_psi(const_ref, const_diff) == 1.0


def test_categorical_psi_stable_and_shifted() -> None:
    rng = np.random.default_rng(123)
    ref = pd.Series(rng.choice(["North", "South", "East", "West"], size=400, p=[0.25, 0.25, 0.25, 0.25]))
    same = pd.Series(rng.choice(["North", "South", "East", "West"], size=400, p=[0.25, 0.25, 0.25, 0.25]))
    shifted = pd.Series(rng.choice(["North", "South", "East", "Unknown"], size=400, p=[0.6, 0.1, 0.1, 0.2]))

    assert compute_categorical_psi(ref, same) < 0.1
    assert compute_categorical_psi(ref, shifted) > 0.25


def test_mean_zscore_and_zero_std() -> None:
    ref = pd.Series([10.0, 12.0, 8.0, 10.0, 11.0, 9.0])
    shifted = pd.Series([20.0, 21.0, 19.0, 20.0, 22.0, 18.0])
    z = compute_mean_zscore(ref, shifted)
    assert z is not None
    assert z > 3.0

    const_ref = pd.Series([5.0] * 20)
    assert compute_mean_zscore(const_ref, shifted) is None


def test_detect_drift_skips_small_samples() -> None:
    ref = pd.DataFrame({"amount": [10.0, 20.0, 30.0], "region": ["A", "B", "C"]})
    cur = pd.DataFrame({"amount": [100.0, 200.0, 300.0], "region": ["X", "Y", "Z"]})
    results = detect_drift(ref, cur, config=DriftConfig(min_sample_size=20))
    assert len(results) == 2
    assert all(r.check_name == "drift_skipped" for r in results)
    assert all(r.status == CheckStatus.PASSED for r in results)
    assert all(r.severity == Severity.INFO for r in results)


def test_detect_drift_flags_mean_and_variance_shift() -> None:
    rng = np.random.default_rng(99)
    ref = pd.DataFrame({"amount": rng.normal(100, 10, size=500)})
    cur = pd.DataFrame({"amount": rng.normal(140, 25, size=500)})

    results = detect_drift(ref, cur)
    by_check = {r.check_name: r for r in results}
    assert by_check["drift_ks_test"].status == CheckStatus.FAILED
    assert by_check["drift_psi"].status == CheckStatus.FAILED
    assert by_check["drift_zscore"].status == CheckStatus.FAILED
    assert all(r.severity == Severity.CRITICAL for r in results)


def test_false_positive_rate_on_stable_synthetic_draws() -> None:
    """Verify low false-positive rate on stable draws and 100% detection when shifted."""
    rng = np.random.default_rng(2026)
    ref = pd.DataFrame({"metric": rng.normal(0, 1, size=600)})

    stable_failures = 0
    shifted_failures = 0
    trials = 25

    for _ in range(trials):
        stable_cur = pd.DataFrame({"metric": rng.normal(0, 1, size=600)})
        shifted_cur = pd.DataFrame({"metric": rng.normal(1.2, 1, size=600)})

        if any(r.status == CheckStatus.FAILED for r in detect_drift(ref, stable_cur)):
            stable_failures += 1
        if any(r.status == CheckStatus.FAILED for r in detect_drift(ref, shifted_cur)):
            shifted_failures += 1

    assert stable_failures / trials <= 0.05
    assert shifted_failures == trials


def test_pipeline_with_reference_path_is_json_serializable(tmp_path: Path) -> None:
    rng = np.random.default_rng(10)
    ref_path = tmp_path / "reference.csv"
    cur_path = tmp_path / "current.csv"

    pd.DataFrame(
        {
            "amount": rng.normal(100, 10, size=200),
            "region": rng.choice(["North", "South"], size=200, p=[0.5, 0.5]),
        }
    ).to_csv(ref_path, index=False)

    pd.DataFrame(
        {
            "amount": rng.normal(150, 10, size=200),
            "region": rng.choice(["North", "South"], size=200, p=[0.9, 0.1]),
        }
    ).to_csv(cur_path, index=False)

    report = run_quality_pipeline(cur_path, reference_path=ref_path)
    assert report.status == CheckStatus.FAILED
    payload = json.loads(json.dumps(report.to_dict()))
    check_names = {c["check_name"] for c in payload["checks"]}
    assert "drift_ks_test" in check_names
    assert "drift_psi" in check_names
    assert "drift_zscore" in check_names
    assert "drift_categorical_psi" in check_names
