import pandas as pd
import pytest
from core.analysis import analyze


@pytest.fixture
def titanic_like_df():
    return pd.DataFrame({
        "PassengerId": range(1, 21),
        "Pclass":      [1, 2, 3] * 6 + [1, 2],
        "Age":         [22, 38, 26, 35, None, 28, 45, 30, 22, 18,
                        40, 55, 29, 31, 24, 33, 47, 19, 52, 36],
        "Fare":        [7.25, 71.28, 7.92, 53.1, 8.05, 8.46, 51.86, 21.07,
                        11.13, 30.07, 16.7, 26.55, 8.05, 31.27, 7.85, 16.0,
                        29.12, 13.0, 7.92, 9.5],
        "Sex":         ["male", "female"] * 10,
        "Survived":    [0, 1, 1, 1, 0, 0, 0, 0, 1, 1,
                        0, 1, 0, 0, 0, 1, 0, 1, 0, 1],
    })


@pytest.fixture
def profile_stub():
    return {
        "missing_values": [{"column": "Age", "missing_count": 1, "missing_pct": 5.0}]
    }


# ── Output structure ───────────────────────────────────────────────────────────

def test_analyze_returns_all_top_level_keys(titanic_like_df, profile_stub):
    result = analyze(profile_stub, titanic_like_df)
    assert set(result.keys()) == {"task_detection", "exploratory", "supervised", "recommendations"}


def test_analyze_task_detection_is_dict(titanic_like_df, profile_stub):
    result = analyze(profile_stub, titanic_like_df)
    assert isinstance(result["task_detection"], dict)
    assert "mode" in result["task_detection"]


def test_analyze_exploratory_has_all_keys(titanic_like_df, profile_stub):
    result = analyze(profile_stub, titanic_like_df)
    expected = {"outliers", "skewness", "near_zero_variance", "high_cardinality", "multicollinearity"}
    assert expected == set(result["exploratory"].keys())


def test_analyze_supervised_runs_when_target_found(titanic_like_df, profile_stub):
    result = analyze(profile_stub, titanic_like_df)
    if result["task_detection"]["mode"] == "supervised":
        assert result["supervised"] is not None
        assert "leakage" in result["supervised"]
        assert "feature_importance" in result["supervised"]


def test_analyze_supervised_is_none_in_exploratory_mode(profile_stub):
    df = pd.DataFrame({
        "name": [f"person_{i}" for i in range(20)],
        "city": ["NY", "LA"] * 10,
        "zip":  range(20),
    })
    result = analyze(profile_stub, df)
    assert result["task_detection"]["mode"] == "exploratory"
    assert result["supervised"] is None


def test_analyze_recommendations_is_list(titanic_like_df, profile_stub):
    result = analyze(profile_stub, titanic_like_df)
    assert isinstance(result["recommendations"], list)


def test_analyze_recommendations_sorted_by_priority(titanic_like_df, profile_stub):
    result = analyze(profile_stub, titanic_like_df)
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    priorities = [r["priority"] for r in result["recommendations"]]
    assert priorities == sorted(priorities, key=lambda p: order[p])
