import pandas as pd

# Common names that strongly suggest a target column
_TARGET_KEYWORDS = {
    "target", "label", "labels", "outcome", "output",
    "survived", "survival", "class", "classes", "y",
    "churn", "fraud", "default", "response", "result",
    "diagnosis", "disease", "death", "status", "converted",
    "clicked", "purchased", "approved", "rejected",
}

# Threshold: a column with unique count <= this is candidate for classification
_MAX_CLASS_UNIQUE = 20

# Threshold: target column must have at least this many rows to be meaningful
_MIN_ROWS = 10


def _score_column(col: str, series: pd.Series, is_last: bool) -> float:
    """
    Scores a column on how likely it is to be a target.
    Higher score = more likely target.
    """
    score = 0.0
    col_lower = col.lower().strip()

    # Strong signal: name matches known target keywords
    if col_lower in _TARGET_KEYWORDS:
        score += 3.0

    # Moderate signal: name contains a keyword
    if any(kw in col_lower for kw in _TARGET_KEYWORDS):
        score += 1.5

    # Moderate signal: last column in dataset (common ML convention)
    if is_last:
        score += 1.0

    # Signal: low unique count relative to total (looks like a label)
    unique = series.nunique()
    if 2 <= unique <= _MAX_CLASS_UNIQUE:
        score += 1.0

    # Strong signal: binary 0/1 column
    if set(series.dropna().unique()).issubset({0, 1}):
        score += 2.0

    return score


def _detect_task_type(series: pd.Series) -> tuple[str, str]:
    """
    Given a target column series, returns (task_type, reason).
    """
    unique_vals = series.dropna().unique()
    unique_count = len(unique_vals)
    total = len(series.dropna())

    # Binary classification
    if set(unique_vals).issubset({0, 1}):
        return "classification", "Binary column with values 0 and 1"

    # Regression — continuous numeric: unique count is large relative to total rows
    if pd.api.types.is_numeric_dtype(series) and unique_count > min(_MAX_CLASS_UNIQUE, total * 0.5):
        return "regression", f"Continuous numeric column with {unique_count} unique values"

    # Multi-class classification — low unique count
    if unique_count <= _MAX_CLASS_UNIQUE:
        if series.dtype == object or str(series.dtype) == "string":
            return "classification", f"Categorical column with {unique_count} unique values"
        return "classification", f"Numeric column with only {unique_count} unique values"

    return "unknown", "Could not determine task type"


def detect_task(profile: dict, df: pd.DataFrame) -> dict:
    """
    Analyses the profile and DataFrame to determine:
    - Whether a target column exists
    - Whether the task is classification, regression, or exploratory
    - Confidence score and reasoning

    Returns a structured dict consumed by the analysis orchestrator.
    """
    if len(df) < _MIN_ROWS:
        return {"mode": "exploratory", "reason": "Dataset too small for task detection"}

    columns = list(df.columns)
    scores = {}

    for i, col in enumerate(columns):
        is_last = i == len(columns) - 1
        score = _score_column(col, df[col], is_last)
        if score > 0:
            scores[col] = score

    if not scores:
        return {"mode": "exploratory", "reason": "No likely target column found"}

    # Pick the highest scoring column
    best_col = max(scores, key=lambda c: scores[c])
    best_score = scores[best_col]

    # Confidence: normalize score to 0-1 range (max possible score ~7.5)
    confidence = round(min(best_score / 7.5, 1.0), 2)

    # If confidence too low, fall back to exploratory
    if confidence < 0.40:
        return {"mode": "exploratory", "reason": "No confident target column found"}

    task_type, reason = _detect_task_type(df[best_col])

    if task_type == "unknown":
        return {"mode": "exploratory", "reason": "Target column found but task type unclear"}

    return {
        "mode": "supervised",
        "task_type": task_type,
        "target": best_col,
        "confidence": confidence,
        "reason": reason,
    }
