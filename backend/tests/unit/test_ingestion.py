from pathlib import Path

import pytest

from backend.app.core.ingestion import (
    DatasetEmptyError,
    DatasetFileNotFoundError,
    DatasetParseError,
    load_csv,
)

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def test_load_clean_csv() -> None:
    df = load_csv(FIXTURES / "clean_sales.csv")
    assert len(df) == 10
    assert list(df.columns) == ["order_id", "customer_region", "amount", "is_paid"]


def test_load_missing_file_raises() -> None:
    with pytest.raises(DatasetFileNotFoundError):
        load_csv(FIXTURES / "does_not_exist.csv")


def test_load_empty_file_raises() -> None:
    with pytest.raises(DatasetEmptyError):
        load_csv(FIXTURES / "empty.csv")


def test_load_latin1_fallback(tmp_path: Path) -> None:
    csv_path = tmp_path / "latin1.csv"
    csv_path.write_bytes("name,city\nJos\xe9,M\xfcnchen\n".encode("latin-1"))
    df = load_csv(csv_path)
    assert df.iloc[0]["name"] == "José"
    assert df.iloc[0]["city"] == "München"


def test_load_malformed_csv_raises(tmp_path: Path) -> None:
    csv_path = tmp_path / "bad.csv"
    csv_path.write_text('a,b\n1,2,3\n4,5\n', encoding="utf-8")
    # Pandas silently handles mismatched columns unless parser errors occur,
    # so force strict error via invalid quote/parser configuration.
    csv_path.write_text('a,b\n1,"unterminated\n2,3\n', encoding="utf-8")
    with pytest.raises(DatasetParseError):
        load_csv(csv_path)
