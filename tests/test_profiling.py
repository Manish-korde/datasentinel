import pandas as pd
import pytest
from core.profiling import (
    get_basic_info,
    get_column_info,
    get_missing_values,
    get_duplicate_rows,
    get_duplicate_columns,
    get_numeric_stats,
    get_categorical_stats,
    get_correlation,
    get_dtype_summary,
    profile,
)


# ── Shared fixtures ────────────────────────────────────────────────────────────

@pytest.fixture
def sample_df():
    return pd.DataFrame({
        "age":    [25, 30, None, 40],
        "salary": [50000, 60000, 70000, 60000],
        "gender": ["M", "F", "F", "M"],
        "city":   ["NY", "LA", "NY", "LA"],
    })


@pytest.fixture
def sample_metadata():
    return {"filename": "test.csv", "encoding": "utf-8", "file_size_kb": 1.5}


# ── Tests ──────────────────────────────────────────────────────────────────────

def test_get_basic_info(sample_df, sample_metadata):
    result = get_basic_info(sample_df, sample_metadata)
    assert result["num_rows"] == 4
    assert result["num_columns"] == 4
    assert result["filename"] == "test.csv"
    assert result["encoding"] == "utf-8"
    assert result["memory_usage_kb"] > 0


def test_get_column_info(sample_df):
    result = get_column_info(sample_df)
    assert len(result) == 4
    age_info = next(c for c in result if c["column"] == "age")
    assert age_info["missing"] == 1
    assert age_info["unique"] == 3  # 25, 30, 40 (None excluded from nunique)


def test_get_missing_values_only_returns_columns_with_missing(sample_df):
    result = get_missing_values(sample_df)
    columns_with_missing = [r["column"] for r in result]
    assert "age" in columns_with_missing
    assert "salary" not in columns_with_missing


def test_get_missing_values_percentage(sample_df):
    result = get_missing_values(sample_df)
    age_row = next(r for r in result if r["column"] == "age")
    assert age_row["missing_count"] == 1
    assert age_row["missing_pct"] == 25.0


def test_get_missing_values_sorted_descending():
    df = pd.DataFrame({
        "a": [None, None, None, 1],
        "b": [None, 2, 3, 4],
    })
    result = get_missing_values(df)
    assert result[0]["column"] == "a"


def test_get_duplicate_rows_none():
    df = pd.DataFrame({"a": [1, 2, 3]})
    assert get_duplicate_rows(df)["duplicate_row_count"] == 0


def test_get_duplicate_rows_found():
    df = pd.DataFrame({"a": [1, 1, 2], "b": [5, 5, 6]})
    assert get_duplicate_rows(df)["duplicate_row_count"] == 1


def test_get_duplicate_columns_found():
    df = pd.DataFrame({"a": [1, 2, 3], "b": [1, 2, 3], "c": [4, 5, 6]})
    result = get_duplicate_columns(df)
    assert len(result) == 1
    assert result[0]["column_a"] == "a"
    assert result[0]["column_b"] == "b"


def test_get_duplicate_columns_none(sample_df):
    result = get_duplicate_columns(sample_df)
    assert result == []


def test_get_numeric_stats(sample_df):
    result = get_numeric_stats(sample_df)
    assert "age" in result
    assert "salary" in result
    assert "mean" in result["age"]
    assert "std" in result["age"]


def test_get_numeric_stats_empty_on_no_numeric():
    df = pd.DataFrame({"name": ["Alice", "Bob"]})
    assert get_numeric_stats(df) == {}


def test_get_categorical_stats(sample_df):
    result = get_categorical_stats(sample_df)
    assert "gender" in result
    assert result["gender"]["unique_count"] == 2
    assert result["gender"]["most_frequent"] in ("M", "F")


def test_get_correlation(sample_df):
    result = get_correlation(sample_df)
    assert "age" in result
    assert "salary" in result


def test_get_correlation_empty_on_single_numeric():
    df = pd.DataFrame({"age": [1, 2, 3], "name": ["a", "b", "c"]})
    assert get_correlation(df) == {}


def test_get_dtype_summary(sample_df):
    result = get_dtype_summary(sample_df)
    total_columns = sum(result.values())
    assert total_columns == 4


def test_profile_returns_all_keys(sample_df, sample_metadata):
    result = profile(sample_df, sample_metadata)
    expected_keys = {
        "basic_info", "column_info", "missing_values", "duplicate_rows",
        "duplicate_columns", "numeric_stats", "categorical_stats",
        "correlation", "dtype_summary",
    }
    assert expected_keys == set(result.keys())
