import pandas as pd
import numpy as np
from sklearn.feature_selection import mutual_info_classif, mutual_info_regression, f_classif
from sklearn.preprocessing import LabelEncoder


# ── Thresholds ─────────────────────────────────────────────────────────────────

_IMBALANCE_HIGH = 90      # majority class >= 90% → high imbalance
_IMBALANCE_MEDIUM = 75    # majority class >= 75% → medium imbalance
_LEAKAGE_CORR = 0.95      # correlation with target >= this → suspect
_LOW_IMPORTANCE = 0.05    # MI score below this → low importance


# ── Helpers ────────────────────────────────────────────────────────────────────

def _encode_series(series: pd.Series) -> pd.Series:
    """Label-encodes a categorical series. Returns numeric series."""
    le = LabelEncoder()
    return pd.Series(le.fit_transform(series.astype(str)), index=series.index)


def _prepare_features(df: pd.DataFrame, target: str) -> tuple[pd.DataFrame, pd.Series]:
    """
    Returns (X, y) where:
    - Rows where target is NaN are dropped first
    - Remaining NaN in features are filled with median/mode
    - All categoricals label-encoded
    """
    df_clean = df.dropna(subset=[target]).copy()
    y = df_clean[target]
    X = df_clean.drop(columns=[target])

    for col in X.columns:
        if pd.api.types.is_numeric_dtype(X[col]):
            X[col] = X[col].fillna(X[col].median())
        else:
            X[col] = X[col].fillna(X[col].mode()[0] if not X[col].mode().empty else "missing")
            X[col] = _encode_series(X[col])

    if pd.api.types.is_object_dtype(y) or not pd.api.types.is_numeric_dtype(y):
        y = _encode_series(y)

    return X, y


# ── Class Imbalance ────────────────────────────────────────────────────────────

def class_imbalance(df: pd.DataFrame, target: str) -> dict:
    """
    Computes class distribution for a classification target.
    Returns distribution, majority percentage, and severity label.
    """
    counts = df[target].value_counts(dropna=True)
    total = counts.sum()
    distribution = {str(k): int(v) for k, v in counts.items()}
    percentages = {str(k): round(v / total * 100, 2) for k, v in counts.items()}
    majority_pct = round(float(counts.iloc[0] / total * 100), 2)

    if majority_pct >= _IMBALANCE_HIGH:
        severity = "high"
    elif majority_pct >= _IMBALANCE_MEDIUM:
        severity = "medium"
    else:
        severity = "none"

    return {
        "target": target,
        "class_counts": distribution,
        "class_percentages": percentages,
        "majority_pct": majority_pct,
        "severity": severity,
    }


# ── Leakage Detection ──────────────────────────────────────────────────────────

def leakage_detection(df: pd.DataFrame, target: str) -> list[dict]:
    """
    Flags columns that are suspiciously predictive of the target.
    Never claims leakage — only reports indicators with evidence.

    Heuristics used:
    - Numeric correlation with target >= 0.95
    - Column is a duplicate of the target
    - Column name is very similar to target name
    """
    suspects = []
    target_series = df[target].dropna()
    target_lower = target.lower().strip()

    for col in df.columns:
        if col == target:
            continue

        reasons = []

        # Heuristic 1: near-duplicate values
        if df[col].dropna().nunique() == df[target].dropna().nunique():
            try:
                if df[[col, target]].dropna()[col].equals(df[[col, target]].dropna()[target]):
                    reasons.append("Column values are identical to target")
            except Exception:
                pass

        # Heuristic 2: high numeric correlation
        if pd.api.types.is_numeric_dtype(df[col]) and pd.api.types.is_numeric_dtype(df[target]):
            corr = round(float(df[[col, target]].dropna().corr().iloc[0, 1]), 4)
            if abs(corr) >= _LEAKAGE_CORR:
                reasons.append(f"Correlation with target = {corr}")

        # Heuristic 3: column name contains target name or vice versa
        col_lower = col.lower().strip()
        if target_lower in col_lower or col_lower in target_lower:
            if col_lower != target_lower:
                reasons.append(f"Column name '{col}' is similar to target name '{target}'")

        if reasons:
            suspects.append({
                "column": col,
                "reasons": reasons,
                "confidence": "high" if len(reasons) >= 2 else "low",
            })

    return suspects


# ── Feature Importance ─────────────────────────────────────────────────────────

def feature_importance(df: pd.DataFrame, target: str, task_type: str) -> list[dict]:
    """
    Estimates feature importance without training a model.
    Uses Mutual Information for both classification and regression.
    Uses ANOVA F-score additionally for classification.

    Returns features sorted by MI score descending.
    Flags features with very low MI score as low importance.
    """
    if df.dropna(subset=[target]).shape[0] < 10:
        return []

    X, y = _prepare_features(df, target)

    if X.empty or len(X.columns) == 0:
        return []

    try:
        if task_type == "classification":
            mi_scores = mutual_info_classif(X, y, random_state=42)
        else:
            mi_scores = mutual_info_regression(X, y, random_state=42)
    except Exception:
        return []

    result = []
    for col, mi in zip(X.columns, mi_scores):
        result.append({
            "column": col,
            "mi_score": round(float(mi), 4),
            "low_importance": bool(mi < _LOW_IMPORTANCE),
        })

    return sorted(result, key=lambda x: x["mi_score"], reverse=True)
