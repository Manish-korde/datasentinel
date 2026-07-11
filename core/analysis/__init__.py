import pandas as pd
from core.task_detection import detect_task
from core.analysis.exploratory import (
    outlier_detection,
    skewness_analysis,
    near_zero_variance,
    high_cardinality,
    multicollinearity,
)
from core.analysis.supervised import (
    class_imbalance,
    leakage_detection,
    feature_importance,
)
from core.analysis.recommendations import build_recommendations


def run_exploratory(df: pd.DataFrame) -> dict:
    """
    Runs all exploratory analyses that require no target column.
    Always executes regardless of task detection result.
    """
    return {
        "outliers":           outlier_detection(df),
        "skewness":           skewness_analysis(df),
        "near_zero_variance": near_zero_variance(df),
        "high_cardinality":   high_cardinality(df),
        "multicollinearity":  multicollinearity(df),
    }


def run_supervised(df: pd.DataFrame, target: str, task_type: str) -> dict:
    """
    Runs all supervised analyses that require a known target column.
    Only executes when task detection returns supervised mode.
    """
    return {
        "class_imbalance":   class_imbalance(df, target) if task_type == "classification" else {},
        "leakage":           leakage_detection(df, target),
        "feature_importance": feature_importance(df, target, task_type),
    }


def analyze(profile: dict, df: pd.DataFrame) -> dict:
    """
    Master orchestrator for V2 analysis.
    Runs all 4 stages in order and returns a single combined dict.

    Stage 1: Task detection
    Stage 2: Exploratory analysis (always runs)
    Stage 3: Supervised analysis (only if target found)
    Stage 4: Recommendation engine
    """
    # Stage 1
    task = detect_task(profile, df)

    # Stage 2
    exploratory = run_exploratory(df)

    # Stage 3
    supervised = None
    if task.get("mode") == "supervised":
        supervised = run_supervised(df, task["target"], task["task_type"])

    # Stage 4
    recommendations = build_recommendations(profile, exploratory, supervised)

    return {
        "task_detection":  task,
        "exploratory":     exploratory,
        "supervised":      supervised,
        "recommendations": recommendations,
    }
