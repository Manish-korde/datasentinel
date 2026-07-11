import pandas as pd
import pytest
from core.task_detection import detect_task


# ── Helpers ────────────────────────────────────────────────────────────────────

def _profile():
    """Minimal profile dict — task detection reads df directly, profile is for future use."""
    return {}


# ── Classification detection ───────────────────────────────────────────────────

def test_detects_binary_target_by_name():
    df = pd.DataFrame({
        "age":      [25, 30, 40, 50, 22, 35, 28, 45, 33, 27],
        "survived": [0, 1, 0, 1, 1, 0, 1, 0, 1, 0],
    })
    result = detect_task(_profile(), df)
    assert result["mode"] == "supervised"
    assert result["target"] == "survived"
    assert result["task_type"] == "classification"


def test_detects_binary_01_column():
    df = pd.DataFrame({
        "feature_a": range(10),
        "feature_b": range(10, 20),
        "label":     [0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
    })
    result = detect_task(_profile(), df)
    assert result["mode"] == "supervised"
    assert result["task_type"] == "classification"


def test_detects_multiclass_categorical_target():
    df = pd.DataFrame({
        "age":    range(10),
        "income": range(10),
        "class":  ["A", "B", "C", "A", "B", "C", "A", "B", "C", "A"],
    })
    result = detect_task(_profile(), df)
    assert result["mode"] == "supervised"
    assert result["task_type"] == "classification"
    assert result["target"] == "class"


# ── Regression detection ───────────────────────────────────────────────────────

def test_detects_regression_target_by_name():
    df = pd.DataFrame({
        "feature_a": range(10),
        "feature_b": range(10),
        "target":    [1.5, 2.3, 4.1, 5.6, 3.2, 7.8, 9.1, 2.2, 6.6, 4.4],
    })
    result = detect_task(_profile(), df)
    assert result["mode"] == "supervised"
    assert result["task_type"] == "regression"
    assert result["target"] == "target"


def test_detects_regression_continuous_last_column():
    import numpy as np
    df = pd.DataFrame({
        "x1": range(20),
        "x2": range(20),
        "y":  np.random.uniform(0, 100, 20),
    })
    result = detect_task(_profile(), df)
    assert result["mode"] == "supervised"
    assert result["target"] == "y"


# ── Exploratory fallback ───────────────────────────────────────────────────────

def test_falls_back_to_exploratory_when_no_target():
    df = pd.DataFrame({
        "name":     ["Alice", "Bob", "Charlie", "Dave", "Eve",
                     "Frank", "Grace", "Hank", "Ivy", "Jack"],
        "city":     ["NY", "LA", "NY", "LA", "NY",
                     "LA", "NY", "LA", "NY", "LA"],
        "zip_code": range(10),
    })
    result = detect_task(_profile(), df)
    assert result["mode"] == "exploratory"


def test_falls_back_to_exploratory_when_dataset_too_small():
    df = pd.DataFrame({
        "a":        [1, 2],
        "survived": [0, 1],
    })
    result = detect_task(_profile(), df)
    assert result["mode"] == "exploratory"


# ── Output structure ───────────────────────────────────────────────────────────

def test_supervised_result_has_required_keys():
    df = pd.DataFrame({
        "age":      range(10),
        "survived": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
    })
    result = detect_task(_profile(), df)
    assert result["mode"] == "supervised"
    for key in ("mode", "task_type", "target", "confidence", "reason"):
        assert key in result


def test_confidence_is_between_0_and_1():
    df = pd.DataFrame({
        "age":      range(10),
        "survived": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
    })
    result = detect_task(_profile(), df)
    assert 0.0 <= result["confidence"] <= 1.0


def test_exploratory_result_has_required_keys():
    df = pd.DataFrame({
        "name": ["Alice", "Bob", "Charlie", "Dave", "Eve",
                 "Frank", "Grace", "Hank", "Ivy", "Jack"],
        "city": ["NY"] * 10,
    })
    result = detect_task(_profile(), df)
    assert result["mode"] == "exploratory"
    assert "reason" in result
