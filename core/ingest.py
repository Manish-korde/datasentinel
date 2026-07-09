import os
import pandas as pd
from charset_normalizer import from_path


def detect_encoding(filepath: str) -> str:
    """
    Reads raw bytes of the file and returns the best-guess encoding string.
    Falls back to 'utf-8' if detection fails.
    """
    result = from_path(filepath).best()
    return result.encoding if result else "utf-8"


def load_csv(filepath: str) -> tuple[pd.DataFrame, dict]:
    """
    Loads a CSV file into a DataFrame.
    Returns the DataFrame and a metadata dict containing
    filename, encoding, and file size in KB.
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"No file found at: {filepath}")

    encoding = detect_encoding(filepath)
    file_size_kb = round(os.path.getsize(filepath) / 1024, 2)

    df = pd.read_csv(filepath, encoding=encoding)

    metadata = {
        "filename": os.path.basename(filepath),
        "encoding": encoding,
        "file_size_kb": file_size_kb,
    }

    return df, metadata
