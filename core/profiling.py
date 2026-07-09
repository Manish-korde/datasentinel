import pandas as pd


def get_basic_info(df: pd.DataFrame, metadata: dict) -> dict:
    """
    Returns file-level and dataframe-level basic facts.
    """
    return {
        "filename": metadata.get("filename"),
        "encoding": metadata.get("encoding"),
        "file_size_kb": metadata.get("file_size_kb"),
        "num_rows": len(df),
        "num_columns": len(df.columns),
        "memory_usage_kb": round(df.memory_usage(deep=True).sum() / 1024, 2),
    }


def get_column_info(df: pd.DataFrame) -> list[dict]:
    """
    Returns per-column metadata: dtype, missing count, unique count, and sample values.
    """
    info = []
    for col in df.columns:
        sample = df[col].dropna().unique()[:3].tolist()
        info.append({
            "column": col,
            "dtype": str(df[col].dtype),
            "missing": int(df[col].isna().sum()),
            "unique": int(df[col].nunique()),
            "examples": sample,
        })
    return info


def get_missing_values(df: pd.DataFrame) -> list[dict]:
    """
    Returns columns that have at least one missing value,
    with count and percentage.
    """
    total = len(df)
    result = []
    for col in df.columns:
        count = int(df[col].isna().sum())
        if count > 0:
            result.append({
                "column": col,
                "missing_count": count,
                "missing_pct": round(count / total * 100, 2),
            })
    return sorted(result, key=lambda x: x["missing_count"], reverse=True)


def get_duplicate_rows(df: pd.DataFrame) -> dict:
    """
    Returns the count of fully duplicate rows.
    """
    return {"duplicate_row_count": int(df.duplicated().sum())}


def get_duplicate_columns(df: pd.DataFrame) -> list[dict]:
    """
    Returns pairs of columns that are identical in values.
    """
    seen = {}
    duplicates = []
    for col in df.columns:
        key = tuple(df[col].tolist())
        if key in seen:
            duplicates.append({"column_a": seen[key], "column_b": col})
        else:
            seen[key] = col
    return duplicates


def get_numeric_stats(df: pd.DataFrame) -> dict:
    """
    Returns descriptive statistics for all numeric columns.
    """
    numeric_df = df.select_dtypes(include="number")
    if numeric_df.empty:
        return {}
    stats = numeric_df.describe().round(4)
    return stats.to_dict()


def get_categorical_stats(df: pd.DataFrame) -> dict:
    """
    Returns value counts, most frequent value, and unique count
    for all non-numeric columns.
    """
    cat_df = df.select_dtypes(exclude="number")
    result = {}
    for col in cat_df.columns:
        counts = df[col].value_counts(dropna=True)
        result[col] = {
            "unique_count": int(df[col].nunique()),
            "most_frequent": str(counts.index[0]) if not counts.empty else None,
            "most_frequent_count": int(counts.iloc[0]) if not counts.empty else 0,
            "value_counts": counts.head(10).to_dict(),
        }
    return result


def get_correlation(df: pd.DataFrame) -> dict:
    """
    Returns the Pearson correlation matrix for numeric columns.
    Returns empty dict if fewer than 2 numeric columns exist.
    """
    numeric_df = df.select_dtypes(include="number")
    if numeric_df.shape[1] < 2:
        return {}
    return numeric_df.corr(numeric_only=True).round(4).to_dict()


def get_dtype_summary(df: pd.DataFrame) -> dict:
    """
    Returns a count of columns grouped by their dtype.
    """
    summary = {}
    for col in df.columns:
        dtype = str(df[col].dtype)
        summary[dtype] = summary.get(dtype, 0) + 1
    return summary


def profile(df: pd.DataFrame, metadata: dict) -> dict:
    """
    Master function. Runs all profiling functions and returns
    a single combined profile dict.
    """
    return {
        "basic_info": get_basic_info(df, metadata),
        "column_info": get_column_info(df),
        "missing_values": get_missing_values(df),
        "duplicate_rows": get_duplicate_rows(df),
        "duplicate_columns": get_duplicate_columns(df),
        "numeric_stats": get_numeric_stats(df),
        "categorical_stats": get_categorical_stats(df),
        "correlation": get_correlation(df),
        "dtype_summary": get_dtype_summary(df),
    }
