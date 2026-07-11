import pandas as pd


# ── Thresholds ─────────────────────────────────────────────────────────────────

_HIGH_CARDINALITY_RATIO = 0.5    # unique / total > 50% → high cardinality
_MIN_CARDINALITY_UNIQUE = 10     # must have at least this many unique values
_NEAR_ZERO_VARIANCE_RATIO = 0.01 # unique / total < 1% → near zero variance
_NEAR_ZERO_MIN_UNIQUE = 2        # columns with >= this many unique values need ratio check only if truly flat
_MULTICOLLINEARITY_THRESHOLD = 0.85
_SKEW_MODERATE = 0.5
_SKEW_HIGH = 1.0


# ── Outlier Detection ──────────────────────────────────────────────────────────

def outlier_detection(df: pd.DataFrame) -> list[dict]:
    """
    Detects outliers in numeric columns using the IQR method.
    A value is an outlier if it falls below Q1 - 1.5*IQR
    or above Q3 + 1.5*IQR.
    Returns one entry per numeric column that has outliers.
    """
    result = []
    numeric_cols = df.select_dtypes(include="number").columns

    for col in numeric_cols:
        series = df[col].dropna()
        if len(series) < 4:
            continue

        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)
        iqr = q3 - q1

        if iqr == 0:
            continue

        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr

        outlier_mask = (series < lower) | (series > upper)
        outlier_count = int(outlier_mask.sum())

        if outlier_count > 0:
            result.append({
                "column": col,
                "outlier_count": outlier_count,
                "outlier_pct": round(outlier_count / len(series) * 100, 2),
                "lower_bound": round(lower, 4),
                "upper_bound": round(upper, 4),
            })

    return sorted(result, key=lambda x: x["outlier_pct"], reverse=True)


# ── Skewness Analysis ──────────────────────────────────────────────────────────

def skewness_analysis(df: pd.DataFrame) -> list[dict]:
    """
    Computes skewness for all numeric columns.
    Labels severity as: normal, moderate, high.
    Only returns columns with at least moderate skew.
    """
    result = []
    numeric_cols = df.select_dtypes(include="number").columns

    for col in numeric_cols:
        series = df[col].dropna()
        if len(series) < 4:
            continue

        skew = round(float(series.skew()), 4)
        abs_skew = abs(skew)

        if abs_skew < _SKEW_MODERATE:
            continue

        severity = "moderate" if abs_skew < _SKEW_HIGH else "high"
        direction = "right" if skew > 0 else "left"

        result.append({
            "column": col,
            "skew": skew,
            "direction": direction,
            "severity": severity,
        })

    return sorted(result, key=lambda x: abs(x["skew"]), reverse=True)


# ── Near-Zero Variance ─────────────────────────────────────────────────────────

def near_zero_variance(df: pd.DataFrame) -> list[dict]:
    """
    Flags columns where almost all values are the same.
    These columns contribute almost no information.
    Checks both numeric and categorical columns.
    """
    result = []
    total = len(df)

    if total == 0:
        return result

    for col in df.columns:
        unique_count = df[col].nunique()
        ratio = unique_count / total

        vc = df[col].value_counts(dropna=True)
        if vc.empty:
            continue

        top_freq = int(vc.iloc[0])
        dominant_pct = top_freq / total * 100

        if dominant_pct < 95.0:
            continue

        result.append({
            "column": col,
            "unique_count": unique_count,
            "unique_ratio": round(ratio, 4),
            "dominant_value": str(vc.index[0]),
            "dominant_freq": top_freq,
            "dominant_pct": round(dominant_pct, 2),
        })

    return result


# ── High Cardinality ───────────────────────────────────────────────────────────

def high_cardinality(df: pd.DataFrame) -> list[dict]:
    """
    Flags categorical columns where the number of unique values
    is very high relative to total rows.
    High cardinality columns are problematic for one-hot encoding.
    Only checks non-numeric columns.
    """
    result = []
    total = len(df)

    if total == 0:
        return result

    cat_cols = df.select_dtypes(exclude="number").columns

    for col in cat_cols:
        unique_count = df[col].nunique()
        ratio = unique_count / total

        if unique_count >= _MIN_CARDINALITY_UNIQUE and ratio >= _HIGH_CARDINALITY_RATIO:
            result.append({
                "column": col,
                "unique_count": unique_count,
                "unique_ratio": round(ratio, 4),
            })

    return sorted(result, key=lambda x: x["unique_ratio"], reverse=True)


# ── Multicollinearity ──────────────────────────────────────────────────────────

def multicollinearity(df: pd.DataFrame) -> list[dict]:
    """
    Detects pairs of numeric columns with high Pearson correlation.
    Only reports each pair once (A↔B, not also B↔A).
    Returns empty list if fewer than 2 numeric columns exist.
    """
    numeric_df = df.select_dtypes(include="number")

    if numeric_df.shape[1] < 2:
        return []

    corr_matrix = numeric_df.corr(numeric_only=True)
    result = []
    cols = list(corr_matrix.columns)

    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            corr_val = round(float(corr_matrix.iloc[i, j]), 4)
            if abs(corr_val) >= _MULTICOLLINEARITY_THRESHOLD:
                result.append({
                    "column_a": cols[i],
                    "column_b": cols[j],
                    "correlation": corr_val,
                })

    return sorted(result, key=lambda x: abs(x["correlation"]), reverse=True)
