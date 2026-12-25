# DataSentinel — Codebase Guide

A living, phase-by-phase reference of every code file in the repository, its purpose, and its key functions/classes. Updated at the end of each phase.

---

## Phase 1: Standalone Core Quality Engine

Pure Python core engine (`dataclasses`, `enum`, `json`, `pandas`, `numpy`) with no web/ORM/queue dependencies.

### Core Package (`backend/app/core/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [\_\_init\_\_.py](backend/app/core/__init__.py) | `backend/app/core/__init__.py` | Public entry point for the core engine; re-exports core models, schema classes (`ColumnSchema`, `SchemaBaseline`, `SchemaError`), drift API (`DriftConfig`, `detect_drift`), and `run_quality_pipeline`. |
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
| [\_\_init\_\_.py](backend/app/core/validation/__init__.py) | `backend/app/core/validation/__init__.py` | Re-exports quality checks, schema classes/errors, and `check_schema_drift`. |
| [quality_checks.py](backend/app/core/validation/quality_checks.py) | `backend/app/core/validation/quality_checks.py` | Evaluates optional schema drift, row-count, missing-value, and duplicate-row rules against a `DatasetProfile`. |
| [schema.py](backend/app/core/validation/schema.py) | `backend/app/core/validation/schema.py` | *(Phase 2)* Schema baseline definition, JSON save/load persistence, and schema drift detection. |

**Key items in `quality_checks.py`:**
- `check_row_count(profile, config)` — Fails if row count is below `min_row_count` or above `max_row_count`; otherwise passes.
- `check_missing_values(profile, config, baseline=None)` — Checks each column's `null_ratio` against global thresholds, or per-column overrides from `baseline` when provided (clamping `warn <= fail` if only one side is overridden).
- `check_duplicates(profile, config)` — Checks `duplicate_row_ratio` against warning and failure thresholds.
- `run_quality_checks(profile, config=None, baseline=None)` — Runs optional `check_schema_drift` (when `baseline` is given), then row-count, missing-value, and duplicate checks.

**Key items in `schema.py`:**
- `SchemaError` — Typed exception for invalid schema structures, missing baseline files, or bad JSON.
- `ColumnSchema` — Expected contract for one column (`name`, `dtype`, `inferred_kind`, `required`, optional per-column `warn_missing_ratio`/`max_missing_ratio` validated in `__post_init__`).
- `SchemaBaseline` — Baseline schema container with `from_profile()`, `from_dataframe()`, `to_dict()`, `from_dict()`, `save()`, and `load()` for JSON persistence.
- `check_schema_drift(profile, baseline)` — Compares incoming profile against baseline and reports:
  - `schema_column_removed`: `FAILED` (critical) for required columns, `WARNING` for optional columns.
  - `schema_column_added`: `WARNING` when `allow_extra_columns=True`, `FAILED` (critical) when `False`.
  - `schema_type_changed`: `FAILED` (critical) if logical `inferred_kind` changed, `WARNING` if only physical `dtype` changed (same kind).
  - `schema_drift`: `PASSED` (info) when no drift is detected.

---

### Statistical Drift (`backend/app/core/drift/`) — *Phase 3*

| File | Path | Purpose |
| :--- | :--- | :--- |
| [\_\_init\_\_.py](backend/app/core/drift/__init__.py) | `backend/app/core/drift/__init__.py` | Re-exports `DriftConfig`, individual drift metric functions, and `detect_drift`. |
| [detector.py](backend/app/core/drift/detector.py) | `backend/app/core/drift/detector.py` | Statistical distribution drift detection using NumPy, Pandas, and SciPy (KS-test, PSI, Z-score). |

**Key items in `detector.py`:**
- `DriftConfig` — Thresholds for KS-test (`ks_alpha`, `ks_warn_stat`, `ks_fail_stat`), PSI (`psi_warn_threshold`, `psi_fail_threshold`, `psi_bins`), Z-score (`zscore_warn_threshold`, `zscore_fail_threshold`), `min_sample_size`, and `include_categorical`; validated in `__post_init__`.
- `compute_ks_test(reference, current)` — Runs SciPy's two-sample Kolmogorov-Smirnov test and returns `(statistic, p_value)`.
- `compute_numeric_psi(reference, current, bins=10)` — Computes numeric Population Stability Index using reference quantile bins with epsilon smoothing (handles constant references and out-of-range values).
- `compute_categorical_psi(reference, current)` — Computes categorical PSI across the union of categories with epsilon smoothing.
- `compute_mean_zscore(reference, current)` — Measures absolute mean shift in reference standard-deviation units; returns `None` if reference has zero variance.
- `detect_drift(reference_df, current_df, config=None, columns=None)` — Compares compatible shared columns (numeric non-bool and optionally categorical), skips columns below `min_sample_size` (`drift_skipped`), and returns `CheckResult`s for `drift_ks_test`, `drift_psi`, `drift_zscore`, and `drift_categorical_psi`.

---

### Reporting & Orchestration (`backend/app/core/reporting/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [\_\_init\_\_.py](backend/app/core/reporting/__init__.py) | `backend/app/core/reporting/__init__.py` | Re-exports `run_quality_pipeline` and `write_json_report`. |
| [reporter.py](backend/app/core/reporting/reporter.py) | `backend/app/core/reporting/reporter.py` | Orchestrates the full end-to-end quality pipeline and serializes reports to disk. |

**Key items in `reporter.py`:**
- `run_quality_pipeline(source_path, ..., baseline=None, reference_path=None, drift_config=None)` — Runs `load_csv` → `profile_dataset` → `run_quality_checks` (with optional `SchemaBaseline`), optionally loads `reference_path` and appends `detect_drift` results, times execution in ms, assigns a UUID and UTC timestamp, captures any `IngestionError` inside `errors` with `status=FAILED`, and returns an `ExecutionReport`.
- `write_json_report(report, output_path)` — Creates parent directories if needed and writes `report.to_dict()` as pretty-printed UTF-8 JSON.

---

## Unit Tests (`backend/tests/unit/`)

| File | Path | What It Tests |
| :--- | :--- | :--- |
| [test_ingestion.py](backend/tests/unit/test_ingestion.py) | `backend/tests/unit/test_ingestion.py` | Clean CSV load, missing file (`DatasetFileNotFoundError`), empty file (`DatasetEmptyError`), `latin-1` encoding fallback, and malformed CSV (`DatasetParseError`). |
| [test_profiling.py](backend/tests/unit/test_profiling.py) | `backend/tests/unit/test_profiling.py` | Numeric column stats, categorical top values, boolean true/false counts, dataset duplicate detection, and header-only (0-row) DataFrame handling. |
| [test_validation.py](backend/tests/unit/test_validation.py) | `backend/tests/unit/test_validation.py` | Invalid `ValidationConfig` rejection, row-count min/max bounds, missing-value pass/warn/fail & severities, duplicate thresholds, and total check count from `run_quality_checks`. |
| [test_reporting.py](backend/tests/unit/test_reporting.py) | `backend/tests/unit/test_reporting.py` | Clean pipeline run + JSON serialization, messy dataset failure detection, clean ingestion-error capture inside `ExecutionReport`, and `write_json_report` file output. |
| [test_schema.py](backend/tests/unit/test_schema.py) | `backend/tests/unit/test_schema.py` | *(Phase 2)* `ColumnSchema` threshold validation, baseline save/load roundtrip & error cases, matching schema pass, added column warn/fail, removed required/optional column fail/warn, logical vs physical type changes, per-column missing-threshold overrides, and pipeline + JSON serialization with a baseline. |
| [test_drift.py](backend/tests/unit/test_drift.py) | `backend/tests/unit/test_drift.py` | *(Phase 3)* `DriftConfig` validation, KS-test stable vs shifted, numeric/categorical PSI (including constant reference), mean Z-score & zero-variance handling, small-sample skipping, mean+variance shift detection, false-positive rate check on synthetic draws, and pipeline + JSON serialization with `reference_path`. |

---

## Test Fixtures (`backend/tests/fixtures/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [clean_sales.csv](backend/tests/fixtures/clean_sales.csv) | `backend/tests/fixtures/clean_sales.csv` | 10-row valid sales dataset expected to pass all Phase 1 checks. |
| [messy_sales.csv](backend/tests/fixtures/messy_sales.csv) | `backend/tests/fixtures/messy_sales.csv` | 10-row sales dataset with missing values and duplicate rows to trigger check failures. |
| [empty.csv](backend/tests/fixtures/empty.csv) | `backend/tests/fixtures/empty.csv` | Zero-byte CSV used to verify empty-file error handling. |
| [schema_added_col.csv](backend/tests/fixtures/schema_added_col.csv) | `backend/tests/fixtures/schema_added_col.csv` | *(Phase 2)* 4-row sales CSV with an extra `coupon_code` column. |
| [schema_removed_col.csv](backend/tests/fixtures/schema_removed_col.csv) | `backend/tests/fixtures/schema_removed_col.csv` | *(Phase 2)* 4-row sales CSV missing the `amount` column. |
| [schema_type_changed.csv](backend/tests/fixtures/schema_type_changed.csv) | `backend/tests/fixtures/schema_type_changed.csv` | *(Phase 2)* 4-row sales CSV where `amount` contains text instead of numbers. |

---

---

## Phase 4: FastAPI REST Layer & SQLAlchemy Persistence

Exposes the core engine over HTTP with FastAPI, Pydantic schemas, SQLAlchemy ORM (SQLite default, PostgreSQL via `DATABASE_URL`), and local CSV upload storage.

### App Bootstrap & Config (`backend/app/` & root)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [config.py](backend/app/config.py) | `backend/app/config.py` | `Settings` (via `pydantic_settings`) loading `database_url`, `upload_dir`, app name, and version from `.env` or defaults. |
| [main.py](backend/app/main.py) | `backend/app/main.py` | FastAPI entrypoint; runs `init_db()` on lifespan startup, registers all routers, and exposes `GET /`. |
| [run_api.bat](run_api.bat) | `run_api.bat` | Windows launcher script starting Uvicorn with `--reload` at `http://127.0.0.1:8000` (Swagger at `/docs`). |

### Database & ORM (`backend/app/db/`, `backend/app/models/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [session.py](backend/app/db/session.py) | `backend/app/db/session.py` | Builds SQLAlchemy engine (auto-creating SQLite folder if needed), `SessionLocal`, `Base`, `init_db()`, and `get_db()` dependency generator. |
| [entities.py](backend/app/models/entities.py) | `backend/app/models/entities.py` | ORM tables: `Dataset` (file metadata & counts), `Pipeline` (JSON configs, optional baseline schema, reference dataset FK), and `Execution` (status, duration, summary, full JSON report). |

### Request / Response Schemas (`backend/app/schemas/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [api.py](backend/app/schemas/api.py) | `backend/app/schemas/api.py` | Pydantic models for datasets, pipelines, baselines, executions, and typed Swagger schemas (`ValidationConfigSchema`, `DriftConfigSchema`). |

### Services (`backend/app/services/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [dataset_service.py](backend/app/services/dataset_service.py) | `backend/app/services/dataset_service.py` | `save_uploaded_dataset()` validates `.csv`, saves to disk, best-effort counts rows/cols via `load_csv`, and stores `Dataset`; plus `list_datasets()` and `get_dataset()`. |
| [pipeline_service.py](backend/app/services/pipeline_service.py) | `backend/app/services/pipeline_service.py` | `create_pipeline()` (validates core configs & reference dataset), `list_pipelines()`, `get_pipeline()`, `delete_pipeline()`, `set_pipeline_baseline()`, `execute_pipeline()` (runs core engine & persists `Execution`), `list_executions()`, and `get_execution()`. |

### API Routes (`backend/app/api/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [dependencies.py](backend/app/api/dependencies.py) | `backend/app/api/dependencies.py` | Re-exports `get_db` for FastAPI route injection. |
| [health.py](backend/app/api/routes/health.py) | `backend/app/api/routes/health.py` | `GET /health` — returns service status, name, and version. |
| [datasets.py](backend/app/api/routes/datasets.py) | `backend/app/api/routes/datasets.py` | `POST /api/datasets/upload`, `GET /api/datasets`, `GET /api/datasets/{dataset_id}`. |
| [pipelines.py](backend/app/api/routes/pipelines.py) | `backend/app/api/routes/pipelines.py` | `POST/GET /api/pipelines`, `GET/DELETE /api/pipelines/{pipeline_id}`, `POST /api/pipelines/{pipeline_id}/baseline`, `POST /api/pipelines/{pipeline_id}/execute`. |
| [executions.py](backend/app/api/routes/executions.py) | `backend/app/api/routes/executions.py` | `GET /api/executions` (optional `pipeline_id` filter) and `GET /api/executions/{execution_id}`. |

### Integration Tests (`backend/tests/integration/`)

| File | Path | What It Tests |
| :--- | :--- | :--- |
| [test_api.py](backend/tests/integration/test_api.py) | `backend/tests/integration/test_api.py` | Uses isolated in-memory SQLite + temp upload dir; tests `/health`, CSV upload & non-CSV rejection, full pipeline lifecycle (create, duplicate `409`, set baseline, execute clean pass & drifted fail, execution history, delete `204`), invalid config `400`, and `404` responses. |

---

## Phase 5: Celery + Redis Async Workers & Scheduling

Adds asynchronous background execution and recurring Celery Beat scheduling (all changes currently local/uncommitted).

### Workers (`backend/app/workers/`)

| File | Path | Purpose |
| :--- | :--- | :--- |
| [celery\_app.py](backend/app/workers/celery_app.py) | `backend/app/workers/celery_app.py` | Configures the `datasentinel` Celery app (Redis broker/backend, JSON serialization, UTC) and Beat schedule for `datasentinel.run_scheduled_pipelines`. |
| [tasks.py](backend/app/workers/tasks.py) | `backend/app/workers/tasks.py` | Background task execution and periodic schedule dispatching. |

**Key items in `tasks.py`:**
- `execute_pipeline_task(execution_id)` — Celery task that opens a DB session, calls `run_existing_execution()`, and returns status/duration metadata.
- `dispatch_due_pipelines(db, now=None, eager=False)` — Finds pipelines with `schedule_enabled=True` whose interval has elapsed, picks the reference (or latest) dataset, creates a pending `Execution`, updates `last_scheduled_at`, and runs it eagerly or queues it via Celery.
- `run_scheduled_pipelines()` — Celery Beat periodic task wrapper calling `dispatch_due_pipelines()`.

### Updates to Existing Phase 4 Files

| File | What Changed in Phase 5 |
| :--- | :--- |
| [config.py](backend/app/config.py) | Added `redis_url` and `celery_beat_interval_seconds` settings. |
| [entities.py](backend/app/models/entities.py) | Added scheduling columns to `Pipeline` (`schedule_enabled`, `schedule_interval_minutes`, `last_scheduled_at`) and lifecycle fields to `Execution` (`celery_task_id`, `error_message`, `started_at`, `completed_at`). |
| [api.py](backend/app/schemas/api.py) | Added `ScheduleUpdateRequest` and new scheduling/lifecycle fields on `PipelineResponse` and `ExecutionResponse`. |
| [pipeline_service.py](backend/app/services/pipeline_service.py) | Added `update_pipeline_schedule()`, `create_pending_execution()`, and `run_existing_execution()` (`pending` → `running` → `passed`/`warning`/`failed`); `execute_pipeline()` now reuses them synchronously. |
| [pipelines.py](backend/app/api/routes/pipelines.py) | Added `PATCH /api/pipelines/{pipeline_id}/schedule` and `?async_run=true` on `POST /api/pipelines/{pipeline_id}/execute` (returns `202 Accepted` or `503` if Redis/Celery is unavailable). |

### Integration Tests (`backend/tests/integration/`)

| File | Path | What It Tests |
| :--- | :--- | :--- |
| [test_workers.py](backend/tests/integration/test_workers.py) | `backend/tests/integration/test_workers.py` | `async_run=true` returning `202` with mocked Celery task ID, `503` handling when Redis is unreachable, `pending` → `passed` execution lifecycle timestamps, and `PATCH /schedule` + `dispatch_due_pipelines` interval logic. |

---

*Next update: Phase 6.*
