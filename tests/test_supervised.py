import pandas as pd
import pytest
from core.analysis.supervised import (
    class_imbalance,
    leakage_detection,
    feature_importance,
)


# ── Shared fixtures ────────────────────────────────────────────────────────────

@pytest.fixture
def balanced_df():
    return pd.DataFrame({
        "age":      [25, 30, 35, 40, 45, 50, 55, 60, 65, 70],
        "income":   [30, 40, 50, 60, 70, 80, 90, 100, 110, 120],
        "survived": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
    })


@pytest.fixture
def imbalanced_df():
    return pd.DataFrame({
        "age":      list(range(20)),
        "survived": [0] * 18 + [1, 1],
    })


# ── Class Imbalance ────────────────────────────────────────────────────────────

def test_class_imbalance_balanced(balanced_df):
    result = class_imbalance(balanced_df, "survived")
    assert result["severity"] == "none"
    assert result["majority_pct"] == 50.0


def test_class_imbalance_high(imbalanced_df):
    result = class_imbalance(imbalanced_df, "survived")
    assert result["severity"] == "high"
    assert result["majority_pct"] >= 90.0


def test_class_imbalance_returns_all_classes(balanced_df):
    result = class_imbalance(balanced_df, "survived")
    assert "0" in result["class_counts"]
    assert "1" in result["class_counts"]


def test_class_imbalance_percentages_sum_to_100(balanced_df):
    result = class_imbalance(balanced_df, "survived")
    total = sum(result["class_percentages"].values())
    assert abs(total - 100.0) < 0.1


def test_class_imbalance_medium():
    df = pd.DataFrame({
        "feature": list(range(20)),
        "target":  [0] * 16 + [1] * 4,
    })
    result = class_imbalance(df, "target")
    assert result["severity"] == "medium"


# ── Leakage Detection ──────────────────────────────────────────────────────────

def test_leakage_detects_high_correlation():
    df = pd.DataFrame({
        "feature":      range(20),
        "target":       range(20),
        "target_copy":  range(20),
    })
    result = leakage_detection(df, "target")
    columns_flagged = [r["column"] for r in result]
    assert "target_copy" in columns_flagged


def test_leakage_detects_similar_name():
    df = pd.DataFrame({
        "age":          range(20),
        "survived":     [0, 1] * 10,
        "survived_flag":[0, 1] * 10,
    })
    result = leakage_detection(df, "survived")
    columns_flagged = [r["column"] for r in result]
    assert "survived_flag" in columns_flagged


def test_leakage_clean_dataset_returns_empty(balanced_df):
    result = leakage_detection(balanced_df, "survived")
    assert result == []


def test_leakage_never_flags_target_itself(balanced_df):
    result = leakage_detection(balanced_df, "survived")
    columns_flagged = [r["column"] for r in result]
    assert "survived" not in columns_flagged


def test_leakage_confidence_high_when_multiple_reasons():
    df = pd.DataFrame({
        "survived_copy": [0, 1] * 10,
        "survived":      [0, 1] * 10,
    })
    result = leakage_detection(df, "survived")
    assert any(r["confidence"] == "high" for r in result)


# ── Feature Importance ─────────────────────────────────────────────────────────

def test_feature_importance_classification(balanced_df):
    result = feature_importance(balanced_df, "survived", "classification")
    assert len(result) > 0
    columns = [r["column"] for r in result]
    assert "age" in columns
    assert "survived" not in columns


def test_feature_importance_regression():
    df = pd.DataFrame({
        "x1": range(20),
        "x2": [i * 2 for i in range(20)],
        "y":  [i * 3 + 1 for i in range(20)],
    })
    result = feature_importance(df, "y", "regression")
    assert len(result) > 0


def test_feature_importance_sorted_descending(balanced_df):
    result = feature_importance(balanced_df, "survived", "classification")
    scores = [r["mi_score"] for r in result]
    assert scores == sorted(scores, reverse=True)


def test_feature_importance_flags_low_importance():
    df = pd.DataFrame({
        "useful":   [i * 10 for i in range(20)],
        "noise":    [1] * 20,
        "target":   [0, 1] * 10,
    })
    result = feature_importance(df, "target", "classification")
    noise_row = next((r for r in result if r["column"] == "noise"), None)
    assert noise_row is not None
    assert noise_row["low_importance"] is True


def test_feature_importance_empty_on_small_dataset():
    df = pd.DataFrame({
        "a": [1, 2],
        "b": [0, 1],
    })
    result = feature_importance(df, "b", "classification")
    assert result == []
