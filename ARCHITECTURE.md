# System Architecture

## Architectural Style

**Modular Monolith with Asynchronous Background Execution.**

A single backend codebase enforces clear separation between:
- **Core Engine** (pure Python, framework-independent)
- **Service Layer** (orchestrates storage, DB, engine, and alerts)
- **API Layer** (FastAPI REST endpoints)
- **Async Workers** (Celery worker + Celery Beat scheduler over Redis)

## High-Level System Diagram

```mermaid
flowchart LR
    User["User"] --> React["React Dashboard (Vite)"]
    React --> API["FastAPI Backend"]
    API --> PG["PostgreSQL"]
    API --> MinIO["MinIO Object Storage"]
    API --> Redis["Redis Broker / Queue"]
    Beat["Celery Beat Scheduler"] --> Redis
    Redis --> Worker["Celery Worker"]
    Worker --> Engine["Core Quality & Drift Engine"]
    Engine --> Ingestion["Ingestion"]
    Engine --> Validation["Schema & Quality Checks"]
    Engine --> Drift["Distribution Drift Detection"]
    Worker --> PG
    Worker --> Alerts["Alert Service (Webhook / Email)"]
```

## Component Responsibilities

| Component | Responsibility |
| --- | --- |
| **React Dashboard** | Dataset upload, pipeline configuration, execution history, drift charts, lineage view |
| **FastAPI Backend** | REST API, request validation, metadata & pipeline management |
| **PostgreSQL** | Pipeline definitions, baseline schemas, execution records, metrics, alerts, lineage |
| **MinIO** | S3-compatible local storage for raw uploaded datasets and reference snapshots |
| **Redis** | Task broker and result/status queue for Celery |
| **Celery Worker** | Executes asynchronous validation, profiling, and drift jobs |
| **Celery Beat** | Triggers scheduled recurring pipeline executions |
| **Core Engine** | Framework-independent ingestion, profiling, schema/quality validation, drift detection, and JSON report generation |

## Critical Design Boundary

```text
Core Engine  <-- NO imports from FastAPI, SQLAlchemy, Celery, Redis, MinIO, or React
```

Input: dataset source(s) + validation configuration (plain Python / Pydantic models).
Output: structured, JSON-serializable execution report (status, checks, metrics, drift findings, errors).

## Data Flow (Pipeline Execution)

1. **Data Arrives:** User uploads a CSV/JSON file (stored in MinIO) or triggers a configured database source.
2. **Job Queued:** FastAPI creates a `pending` execution record in PostgreSQL and enqueues a Celery task via Redis.
3. **Engine Runs:** Celery worker fetches the dataset (and reference dataset if configured) and runs the Core Engine.
4. **Reliability Evaluated:**
   - Schema validation & schema drift (added/removed/type-changed columns)
   - Quality checks (missing ratios, duplicates, row-count bounds/anomalies)
   - Statistical drift checks (KS-test, PSI, Z-score)
5. **Results Persisted:** Execution status (`passed`, `warning`, `failed`), metrics, and structured report are saved to PostgreSQL.
6. **Alerts Triggered:** If thresholds are violated, Alert Service dispatches a webhook/email notification and tracks recovery on subsequent runs.
