"""Safe CSV ingestion with explicit, typed error handling."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd


class IngestionError(Exception):
    """Base exception for dataset ingestion failures."""


class DatasetFileNotFoundError(IngestionError):
    """Raised when the dataset file path does not exist or is not a file."""


class DatasetEmptyError(IngestionError):
    """Raised when the CSV file is completely empty or has no columns/rows."""


class DatasetParseError(IngestionError):
    """Raised when the CSV cannot be decoded or parsed safely."""


def load_csv(
    path: str | Path,
    *,
    encoding: str | None = None,
    delimiter: str = ",",
    read_csv_kwargs: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Load a CSV file into a pandas DataFrame with validation.

    If ``encoding`` is not specified, UTF-8 is tried first, then ``latin-1``.
    """
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise DatasetFileNotFoundError(f"CSV file not found: {file_path}")

    if file_path.stat().st_size == 0:
        raise DatasetEmptyError(f"CSV file is empty: {file_path}")

    encodings = [encoding] if encoding else ["utf-8-sig", "utf-8", "latin-1"]
    extra_kwargs = dict(read_csv_kwargs or {})

    last_decode_error: UnicodeDecodeError | None = None
    for enc in encodings:
        try:
            df = pd.read_csv(
                file_path,
                encoding=enc,
                sep=delimiter,
                **extra_kwargs,
            )
            break
        except UnicodeDecodeError as exc:
            last_decode_error = exc
        except pd.errors.EmptyDataError as exc:
            raise DatasetEmptyError(f"CSV file contains no parseable data: {file_path}") from exc
        except pd.errors.ParserError as exc:
            raise DatasetParseError(f"Malformed CSV file '{file_path}': {exc}") from exc
    else:
        raise DatasetParseError(
            f"Unable to decode CSV file '{file_path}' with encodings {encodings}: {last_decode_error}"
        ) from last_decode_error

    if df.columns.size == 0:
        raise DatasetEmptyError(f"CSV file has no columns: {file_path}")

    return df
