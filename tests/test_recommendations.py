import pytest
from core.analysis.recommendations import build_recommendations


# ── Helpers ────────────────────────────────────────────────────────────────────

def _empty_profile():
    return {"missing_values": []}


def _empty_exploratory():
    return {
        "near_zero_variance": [],
        "high_cardinality": [],
        "multicollinearity": [],
        "skewness": [],
        "outliers": [],
    }


# ── Missing value rules ────────────────────────────────────────────────────────

def test_high_missing_produces_high_priority():
    profile = {"missing_values": [{"column": "Cabin", "missing_pct": 77.5, "missing_count": 100}]}
    result = build_recommendations(profile, _empty_exploratory())
    assert any(r["column"] == "Cabin" and r["priority"] == "HIGH" for r in result)


def test_medium_missing_produces_medium_priority():
    profile = {"missing_values": [{"column": "Age", "missing_pct": 45.0, "missing_count": 50}]}
    result = build_recommendations(profile, _empty_exploratory())
    assert any(r["column"] == "Age" and r["priority"] == "MEDIUM" for r in result)


def test_low_missing_produces_no_recommendation():
    profile = {"missing_values": [{"column": "Fare", "missing_pct": 0.1, "missing_count": 1}]}
    result = build_recommendations(profile, _empty_exploratory())
    assert not any(r["column"] == "Fare" for r in result)


# ── Exploratory rules ──────────────────────────────────────────────────────────

def test_near_zero_variance_produces_high_priority():
    exploratory = {**_empty_exploratory(), "near_zero_variance": [{
        "column": "country", "unique_count": 1,
        "unique_ratio": 0.01, "dominant_value": "India", "dominant_freq": 100, "dominant_pct": 100.0,
    }]}
    result = build_recommendations(_empty_profile(), exploratory)
    assert any(r["column"] == "country" and r["priority"] == "HIGH" for r in result)


def test_high_cardinality_produces_medium_priority():
    exploratory = {**_empty_exploratory(), "high_cardinality": [{
        "column": "customer_id", "unique_count": 5000, "unique_ratio": 0.99,
    }]}
    result = build_recommendations(_empty_profile(), exploratory)
    assert any(r["column"] == "customer_id" and r["priority"] == "MEDIUM" for r in result)


def test_multicollinearity_produces_medium_priority():
    exploratory = {**_empty_exploratory(), "multicollinearity": [{
        "column_a": "Pclass", "column_b": "Class", "correlation": 0.997,
    }]}
    result = build_recommendations(_empty_profile(), exploratory)
    assert any("Pclass" in r["column"] and r["priority"] == "MEDIUM" for r in result)


def test_high_skew_produces_low_priority():
    exploratory = {**_empty_exploratory(), "skewness": [{
        "column": "Fare", "skew": 2.5, "direction": "right", "severity": "high",
    }]}
    result = build_recommendations(_empty_profile(), exploratory)
    assert any(r["column"] == "Fare" and r["priority"] == "LOW" for r in result)


def test_moderate_skew_produces_no_recommendation():
    exploratory = {**_empty_exploratory(), "skewness": [{
        "column": "Age", "skew": 0.7, "direction": "right", "severity": "moderate",
    }]}
    result = build_recommendations(_empty_profile(), exploratory)
    assert not any(r["column"] == "Age" for r in result)


def test_high_outlier_pct_produces_medium_priority():
    exploratory = {**_empty_exploratory(), "outliers": [{
        "column": "Fare", "outlier_count": 15, "outlier_pct": 12.0,
        "lower_bound": 0.0, "upper_bound": 100.0,
    }]}
    result = build_recommendations(_empty_profile(), exploratory)
    assert any(r["column"] == "Fare" and r["priority"] == "MEDIUM" for r in result)


# ── Supervised rules ───────────────────────────────────────────────────────────

def test_high_class_imbalance_produces_high_priority():
    supervised = {
        "class_imbalance": {"target": "survived", "majority_pct": 92.0, "severity": "high"},
        "leakage": [],
        "feature_importance": [],
    }
    result = build_recommendations(_empty_profile(), _empty_exploratory(), supervised)
    assert any(r["column"] == "survived" and r["priority"] == "HIGH" for r in result)


def test_leakage_suspect_produces_high_priority():
    supervised = {
        "class_imbalance": {},
        "leakage": [{"column": "target_copy", "reasons": ["Correlation = 0.998"], "confidence": "high"}],
        "feature_importance": [],
    }
    result = build_recommendations(_empty_profile(), _empty_exploratory(), supervised)
    assert any(r["column"] == "target_copy" and r["priority"] == "HIGH" for r in result)


def test_low_importance_produces_low_priority():
    supervised = {
        "class_imbalance": {},
        "leakage": [],
        "feature_importance": [{"column": "noise", "mi_score": 0.001, "low_importance": True}],
    }
    result = build_recommendations(_empty_profile(), _empty_exploratory(), supervised)
    assert any(r["column"] == "noise" and r["priority"] == "LOW" for r in result)


def test_no_supervised_input_still_works():
    result = build_recommendations(_empty_profile(), _empty_exploratory(), None)
    assert isinstance(result, list)


# ── Sorting ────────────────────────────────────────────────────────────────────

def test_recommendations_sorted_high_before_low():
    profile = {"missing_values": [
        {"column": "Cabin", "missing_pct": 77.5, "missing_count": 100},
    ]}
    exploratory = {**_empty_exploratory(), "skewness": [{
        "column": "Fare", "skew": 2.5, "direction": "right", "severity": "high",
    }]}
    result = build_recommendations(profile, exploratory)
    priorities = [r["priority"] for r in result]
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    assert priorities == sorted(priorities, key=lambda p: order[p])


def test_empty_inputs_returns_empty_list():
    result = build_recommendations(_empty_profile(), _empty_exploratory())
    assert result == []
