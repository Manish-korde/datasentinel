from __future__ import annotations

# Priority ordering for sorting
_PRIORITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


def _rec(column: str, issue: str, action: str, priority: str, reason: str) -> dict:
    return {
        "column": column,
        "issue": issue,
        "action": action,
        "priority": priority,
        "reason": reason,
    }


# ── Rules from missing values ──────────────────────────────────────────────────

def _rules_missing(missing_values: list[dict]) -> list[dict]:
    recs = []
    for row in missing_values:
        pct = row["missing_pct"]
        col = row["column"]
        if pct >= 60:
            recs.append(_rec(
                col, f"{pct}% missing values",
                "Consider dropping this column",
                "HIGH",
                "More than 60% of values are missing. Imputation is unlikely to be reliable.",
            ))
        elif pct >= 40:
            recs.append(_rec(
                col, f"{pct}% missing values",
                "Investigate before imputing",
                "MEDIUM",
                "Between 40-60% missing. Imputation may introduce significant bias.",
            ))
    return recs


# ── Rules from exploratory analysis ───────────────────────────────────────────

def _rules_near_zero_variance(nzv: list[dict]) -> list[dict]:
    return [
        _rec(
            row["column"],
            f"Near-zero variance ({row['dominant_pct']}% dominant value)",
            "Consider dropping this column",
            "HIGH",
            f"'{row['dominant_value']}' appears in {row['dominant_pct']}% of rows. Column contributes almost no information.",
        )
        for row in nzv
    ]


def _rules_high_cardinality(hc: list[dict]) -> list[dict]:
    return [
        _rec(
            row["column"],
            f"High cardinality ({row['unique_count']} unique values)",
            "Use target encoding or embedding instead of one-hot encoding",
            "MEDIUM",
            f"{row['unique_count']} unique values ({round(row['unique_ratio']*100, 1)}% of rows). One-hot encoding would create too many features.",
        )
        for row in hc
    ]


def _rules_multicollinearity(mc: list[dict]) -> list[dict]:
    return [
        _rec(
            f"{row['column_a']} / {row['column_b']}",
            f"High correlation ({row['correlation']})",
            f"Consider dropping one of '{row['column_a']}' or '{row['column_b']}'",
            "MEDIUM",
            f"Pearson correlation = {row['correlation']}. Keeping both may cause multicollinearity issues in linear models.",
        )
        for row in mc
    ]


def _rules_skewness(skew: list[dict]) -> list[dict]:
    recs = []
    for row in skew:
        if row["severity"] == "high":
            recs.append(_rec(
                row["column"],
                f"High {row['direction']}-skew (skew={row['skew']})",
                "Consider log or Box-Cox transform",
                "LOW",
                f"Skewness of {row['skew']} may hurt distance-based and linear models.",
            ))
    return recs


def _rules_outliers(outliers: list[dict]) -> list[dict]:
    recs = []
    for row in outliers:
        if row["outlier_pct"] >= 10:
            recs.append(_rec(
                row["column"],
                f"{row['outlier_pct']}% outliers detected",
                "Investigate and consider capping or removing outliers",
                "MEDIUM",
                f"{row['outlier_count']} values fall outside IQR bounds [{row['lower_bound']}, {row['upper_bound']}].",
            ))
    return recs


# ── Rules from supervised analysis ────────────────────────────────────────────

def _rules_class_imbalance(imbalance: dict) -> list[dict]:
    if not imbalance or imbalance.get("severity") == "none":
        return []

    severity = imbalance["severity"]
    majority_pct = imbalance["majority_pct"]

    if severity == "high":
        return [_rec(
            imbalance["target"],
            f"Severe class imbalance ({majority_pct}% majority class)",
            "Use stratified split, SMOTE, or class weights",
            "HIGH",
            f"Majority class dominates at {majority_pct}%. A naive model will predict majority class always.",
        )]
    return [_rec(
        imbalance["target"],
        f"Moderate class imbalance ({majority_pct}% majority class)",
        "Consider oversampling minority class or using class weights",
        "MEDIUM",
        f"Majority class at {majority_pct}%. Model may be biased toward majority class.",
    )]


def _rules_leakage(leakage: list[dict]) -> list[dict]:
    return [
        _rec(
            row["column"],
            "Possible data leakage indicator",
            "Investigate before including in model",
            "HIGH",
            " | ".join(row["reasons"]),
        )
        for row in leakage
    ]


def _rules_low_importance(importance: list[dict]) -> list[dict]:
    return [
        _rec(
            row["column"],
            f"Low feature importance (MI score={row['mi_score']})",
            "Consider dropping this feature",
            "LOW",
            "Very low mutual information with target. May add noise without predictive value.",
        )
        for row in importance
        if row["low_importance"]
    ]


# ── Master function ────────────────────────────────────────────────────────────

def build_recommendations(
    profile: dict,
    exploratory: dict,
    supervised: dict | None = None,
) -> list[dict]:
    """
    Pure rule engine. Consumes outputs from profiling and analysis stages.
    Returns a flat list of recommendations sorted by priority (HIGH first).

    Args:
        profile:     Output of profiling.profile()
        exploratory: Output of run_exploratory()
        supervised:  Output of run_supervised() — None if exploratory mode
    """
    recs = []

    # Rules from profiling
    recs += _rules_missing(profile.get("missing_values", []))

    # Rules from exploratory
    recs += _rules_near_zero_variance(exploratory.get("near_zero_variance", []))
    recs += _rules_high_cardinality(exploratory.get("high_cardinality", []))
    recs += _rules_multicollinearity(exploratory.get("multicollinearity", []))
    recs += _rules_skewness(exploratory.get("skewness", []))
    recs += _rules_outliers(exploratory.get("outliers", []))

    # Rules from supervised (optional)
    if supervised:
        recs += _rules_class_imbalance(supervised.get("class_imbalance", {}))
        recs += _rules_leakage(supervised.get("leakage", []))
        recs += _rules_low_importance(supervised.get("feature_importance", []))

    return sorted(recs, key=lambda r: _PRIORITY_ORDER.get(r["priority"], 99))
