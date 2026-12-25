# DataSentinel — Codebase Guide

A living, phase-by-phase reference of every code file in the repository, its purpose, and its key functions/classes. Updated at the end of each phase.

---

## Phase 1: Standalone Core Quality Engine

Pure Python core engine (`dataclasses`, `enum`, `json`, `pandas`, `numpy`) with no web/ORM/queue dependencies.

### Core Package (`backend/app/core/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [\_\_init\_\_.py](backend/app/core/__init__.py) | `backend/app/core/__init__.py` | Public entry point for the core engine; re-exports core models and `run_quality_pipeline`. |
| [models.py](backend/app/core/models.py) | `backend/app/core/models.py` | Framework-independent data contracts (enums and frozen dataclasses) shared across all pipeline stages. |

**Key items in `models.py`:**
- `CheckStatus` / `Severity` — Enums for check outcomes (`passed`, `warning`, `failed`) and severity levels (`info`, `warning`, `critical`).
- `ValidationConfig` — Holds row-count, missing-ratio, and duplicate-ratio thresholds; `__post_init__()` validates bounds and raises `ValueError` on invalid configs.
- `ColumnProfile` / `DatasetProfile` — Immutable schema and statistical summaries for individual columns and the full dataset.
- `CheckResult` — Structured outcome of a single quality check (status, severity, message, column, observed value, threshold).
- `ExecutionReport` — Complete run result including metadata, profile, checks, summary counts, and errors; `to_dict()` recursively converts enums/dataclasses into a JSON-serializable dict.

---

### Ingestion (`backend/app/core/ingestion/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [\_\_init\_\_.py](backend/app/core/ingestion/__init__.py) | `backend/app/core/ingestion/__init__.py` | Re-exports `load_csv` and all typed ingestion exceptions. |
| [csv_loader.py](backend/app/core/ingestion/csv_loader.py) | `backend/app/core/ingestion/csv_loader.py` | Safe CSV loading with encoding fallback and explicit typed error handling. |

**Key items in `csv_loader.py`:**
- `IngestionError` (base), `DatasetFileNotFoundError`, `DatasetEmptyError`, `DatasetParseError` — Typed exceptions for missing, empty, or malformed CSV files.
- `load_csv(path, encoding=None, delimiter=",", read_csv_kwargs=None)` — Verifies file existence and non-zero size, tries `utf-8-sig` → `utf-8` → `latin-1` (unless an encoding is specified), catches pandas empty/parser errors, rejects headerless DataFrames, and returns a `pd.DataFrame`.

---

### Profiling (`backend/app/core/profiling/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [\_\_init\_\_.py](backend/app/core/profiling/__init__.py) | `backend/app/core/profiling/__init__.py` | Re-exports `profile_column` and `profile_dataset`. |
| [profiler.py](backend/app/core/profiling/profiler.py) | `backend/app/core/profiling/profiler.py` | Computes schema metadata, missingness, duplicate stats, and type-specific column statistics. |

**Key items in `profiler.py`:**
- `profile_column(series)` — Infers column kind (`boolean`, `numeric`, `datetime`, or `categorical`), counts nulls/uniques, and computes stats (`min`/`max`/`mean`/`std`/`median`/`q25`/`q75` for numeric, `true_count`/`false_count` for boolean, top 5 values for categorical, `min`/`max` for datetime).
- `profile_dataset(df)` — Calculates dataset row/column counts, duplicate row count and ratio, and profiles every column into a `DatasetProfile`.

---

### Validation (`backend/app/core/validation/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [\_\_init\_\_.py](backend/app/core/validation/__init__.py) | `backend/app/core/validation/__init__.py` | Re-exports individual check functions and `run_quality_checks`. |
| [quality_checks.py](backend/app/core/validation/quality_checks.py) | `backend/app/core/validation/quality_checks.py` | Evaluates row-count, missing-value, and duplicate-row rules against a `DatasetProfile`. |

**Key items in `quality_checks.py`:**
- `check_row_count(profile, config)` — Fails if row count is below `min_row_count` or above `max_row_count`; otherwise passes.
- `check_missing_values(profile, config)` — Checks each column's `null_ratio` against `warn_missing_ratio` and `max_missing_ratio`, returning one `CheckResult` per column.
- `check_duplicates(profile, config)` — Checks `duplicate_row_ratio` against warning and failure thresholds.
- `run_quality_checks(profile, config=None)` — Runs all Phase 1 checks (using default `ValidationConfig` if omitted) and returns the combined list of `CheckResult`s.

---

### Reporting & Orchestration (`backend/app/core/reporting/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [\_\_init\_\_.py](backend/app/core/reporting/__init__.py) | `backend/app/core/reporting/__init__.py` | Re-exports `run_quality_pipeline` and `write_json_report`. |
| [reporter.py](backend/app/core/reporting/reporter.py) | `backend/app/core/reporting/reporter.py` | Orchestrates the full end-to-end quality pipeline and serializes reports to disk. |

**Key items in `reporter.py`:**
- `run_quality_pipeline(source_path, ...)` — Runs `load_csv` → `profile_dataset` → `run_quality_checks`, times execution in ms, assigns a UUID and UTC timestamp, captures any `IngestionError` inside `errors` with `status=FAILED`, and returns an `ExecutionReport`.
- `write_json_report(report, output_path)` — Creates parent directories if needed and writes `report.to_dict()` as pretty-printed UTF-8 JSON.

---

## Unit Tests (`backend/tests/unit/`)

| File | Path | What It Tests |
| :--- | :--- | :--- |
| [test_ingestion.py](backend/tests/unit/test_ingestion.py) | `backend/tests/unit/test_ingestion.py` | Clean CSV load, missing file (`DatasetFileNotFoundError`), empty file (`DatasetEmptyError`), `latin-1` encoding fallback, and malformed CSV (`DatasetParseError`). |
| [test_profiling.py](backend/tests/unit/test_profiling.py) | `backend/tests/unit/test_profiling.py` | Numeric column stats, categorical top values, boolean true/false counts, dataset duplicate detection, and header-only (0-row) DataFrame handling. |
| [test_validation.py](backend/tests/unit/test_validation.py) | `backend/tests/unit/test_validation.py` | Invalid `ValidationConfig` rejection, row-count min/max bounds, missing-value pass/warn/fail & severities, duplicate thresholds, and total check count from `run_quality_checks`. |
| [test_reporting.py](backend/tests/unit/test_reporting.py) | `backend/tests/unit/test_reporting.py` | Clean pipeline run + JSON serialization, messy dataset failure detection, clean ingestion-error capture inside `ExecutionReport`, and `write_json_report` file output. |

---

## Test Fixtures (`backend/tests/fixtures/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [clean_sales.csv](backend/tests/fixtures/clean_sales.csv) | `backend/tests/fixtures/clean_sales.csv` | 10-row valid sales dataset expected to pass all Phase 1 checks. |
| [messy_sales.csv](backend/tests/fixtures/messy_sales.csv) | `backend/tests/fixtures/messy_sales.csv` | 10-row sales dataset with missing values and duplicate rows to trigger check failures. |
| [empty.csv](backend/tests/fixtures/empty.csv) | `backend/tests/fixtures/empty.csv` | Zero-byte CSV used to verify empty-file error handling. |

---

*Next update: Phase 2 — Schema Baseline & Schema Drift Detection.*
