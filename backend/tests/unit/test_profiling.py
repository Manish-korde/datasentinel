import pandas as pd

from backend.app.core.profiling import profile_column, profile_dataset


def test_profile_numeric_column() -> None:
    series = pd.Series([10.0, 20.0, None, 30.0], name="amount")
    profile = profile_column(series)
    assert profile.name == "amount"
    assert profile.inferred_kind == "numeric"
    assert profile.non_null_count == 3
    assert profile.null_count == 1
    assert profile.null_ratio == 0.25
    assert profile.unique_count == 3
    assert profile.stats["min"] == 10.0
    assert profile.stats["max"] == 30.0
    assert profile.stats["mean"] == 20.0
    assert profile.stats["median"] == 20.0


def test_profile_categorical_and_boolean_columns() -> None:
    df = pd.DataFrame(
        {
            "region": ["North", "South", "North", "East"],
            "active": [True, False, True, True],
        }
    )
    profile = profile_dataset(df)
    assert profile.row_count == 4
    assert profile.column_count == 2
    assert profile.duplicate_row_count == 1

    region_profile = profile.columns[0]
    assert region_profile.inferred_kind == "categorical"
    assert region_profile.stats["top_values"]["North"] == 2

    active_profile = profile.columns[1]
    assert active_profile.inferred_kind == "boolean"
    assert active_profile.stats["true_count"] == 3
    assert active_profile.stats["false_count"] == 1


def test_profile_dataset_duplicates() -> None:
    df = pd.DataFrame({"id": [1, 1, 2, 3], "val": ["a", "a", "b", "c"]})
    profile = profile_dataset(df)
    assert profile.duplicate_row_count == 1
    assert profile.duplicate_row_ratio == 0.25


def test_profile_header_only_dataframe() -> None:
    df = pd.DataFrame(columns=["a", "b"])
    profile = profile_dataset(df)
    assert profile.row_count == 0
    assert profile.column_count == 2
    assert profile.duplicate_row_ratio == 0.0
