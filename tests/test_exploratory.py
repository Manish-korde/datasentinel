import pandas as pd
import pytest
from core.analysis.exploratory import (
    outlier_detection,
    skewness_analysis,
    near_zero_variance,
    high_cardinality,
    multicollinearity,
)


# ── Outlier Detection ──────────────────────────────────────────────────────────

def test_outlier_detection_finds_outliers():
    df = pd.DataFrame({"age": [20, 21, 22, 23, 24, 25, 26, 27, 28, 200]})
    result = outlier_detection(df)
    assert len(result) == 1
    assert result[0]["column"] == "age"
    assert result[0]["outlier_count"] == 1


def test_outlier_detection_no_outliers():
    df = pd.DataFrame({"age": [20, 21, 22, 23, 24, 25, 26, 27, 28, 29]})
    result = outlier_detection(df)
    assert result == []


def test_outlier_detection_skips_non_numeric():
    df = pd.DataFrame({"name": ["Alice", "Bob", "Charlie"] * 4})
    result = outlier_detection(df)
    assert result == []


def test_outlier_detection_sorted_by_pct_descending():
    df = pd.DataFrame({
        "a": [10, 11, 12, 13, 14, 15, 16, 17, 18, 1000],
        "b": [10, 11, 12, 13, 14, 15, 16, 17, 1000, 2000],
    })
    result = outlier_detection(df)
    assert len(result) >= 2
    assert result[0]["outlier_pct"] >= result[-1]["outlier_pct"]


# ── Skewness Analysis ──────────────────────────────────────────────────────────

def test_skewness_detects_high_skew():
    df = pd.DataFrame({"income": [1, 1, 1, 1, 1, 1, 1, 1, 1, 10000]})
    result = skewness_analysis(df)
    assert len(result) == 1
    assert result[0]["severity"] == "high"
    assert result[0]["direction"] == "right"


def test_skewness_ignores_normal_distribution():
    df = pd.DataFrame({"age": [20, 21, 22, 23, 24, 25, 26, 27, 28, 29]})
    result = skewness_analysis(df)
    assert result == []


def test_skewness_detects_left_skew():
    df = pd.DataFrame({"score": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, -1000]})
    result = skewness_analysis(df)
    assert len(result) >= 1
    assert result[0]["direction"] == "left"


# ── Near-Zero Variance ─────────────────────────────────────────────────────────

def test_near_zero_variance_detects_constant_column():
    df = pd.DataFrame({"country": ["India"] * 100})
    result = near_zero_variance(df)
    assert len(result) == 1
    assert result[0]["column"] == "country"
    assert result[0]["dominant_pct"] == 100.0


def test_near_zero_variance_ignores_varied_column():
    df = pd.DataFrame({"city": [f"city_{i}" for i in range(100)]})
    result = near_zero_variance(df)
    assert result == []


# ── High Cardinality ───────────────────────────────────────────────────────────

def test_high_cardinality_detects_id_like_column():
    df = pd.DataFrame({"customer_id": [f"id_{i}" for i in range(100)]})
    result = high_cardinality(df)
    assert len(result) == 1
    assert result[0]["column"] == "customer_id"


def test_high_cardinality_ignores_numeric_columns():
    df = pd.DataFrame({"id": range(100)})
    result = high_cardinality(df)
    assert result == []


def test_high_cardinality_ignores_low_unique_columns():
    df = pd.DataFrame({"gender": ["M", "F"] * 50})
    result = high_cardinality(df)
    assert result == []


# ── Multicollinearity ──────────────────────────────────────────────────────────

def test_multicollinearity_detects_correlated_pair():
    df = pd.DataFrame({
        "height":     [150, 160, 170, 180, 190] * 4,
        "arm_length": [60,  64,  68,  72,  76]  * 4,
    })
    result = multicollinearity(df)
    assert len(result) == 1
    assert abs(result[0]["correlation"]) >= 0.85


def test_multicollinearity_no_correlation():
    import numpy as np
    rng = pd.DataFrame({
        "a": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        "b": [10, 1, 8, 3, 6, 5, 4, 7, 2, 9],
    })
    result = multicollinearity(rng)
    assert result == []


def test_multicollinearity_returns_each_pair_once():
    df = pd.DataFrame({
        "x": range(20),
        "y": range(20),
        "z": range(20),
    })
    result = multicollinearity(df)
    pairs = [(r["column_a"], r["column_b"]) for r in result]
    assert len(pairs) == len(set(pairs))


def test_multicollinearity_empty_on_single_numeric():
    df = pd.DataFrame({"a": range(10), "b": ["x"] * 10})
    result = multicollinearity(df)
    assert result == []
