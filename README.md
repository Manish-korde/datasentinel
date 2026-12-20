# Data Pipeline Reliability & Quality Monitoring Platform

A local-first, zero-cost platform that monitors incoming datasets across pipeline executions to detect **silent data failures** — incomplete, duplicated, schema-changed, or statistically drifted data that runs without code errors but breaks downstream analytics and machine learning models.

## Problem Statement

Organizations depend on automated data pipelines to transfer, transform, and prepare data for analytics and machine learning. However, pipelines often suffer from **silent failures** — running without code errors while producing incomplete, duplicated, delayed, or statistically shifted data that degrades downstream reports and models.

This platform ingests datasets, runs scheduled validation checks, detects schema and statistical distribution drift, tracks execution history and data lineage, and alerts users when data quality degrades — all runnable locally at zero cloud cost using Docker Compose.

## Core Features (MVP Scope)

- **Ingestion:** Upload and ingest CSV, JSON, and database sources (raw files stored locally in MinIO, S3-compatible object storage).
- **Scheduled Execution:** Trigger and schedule pipeline validation jobs asynchronously using Celery + Redis + Celery Beat.
- **Data Quality Checks:** Schema validation, missing value ratios, duplicate detection, row-count anomaly checks, and basic statistical profiling.
- **Drift Detection (Core Technical Challenge):**
  - *Schema drift:* Detect added, removed, or type-changed columns.
  - *Distribution drift:* Detect statistically significant shifts in valid columns using KS-test, PSI, and Z-score.
- **Observability & Tracking:** Pipeline execution history, historical metric trends, data lineage visualization, and failure alerts (webhook/email) with recovery tracking.
- **Optional Enhancement:** Lightweight JSON-to-plain-English alert explainer (2-sentence summary of what broke).

## Explicitly Out of Scope

- No RAG (document knowledge bases)
- No Deep Learning (statistical drift tests are faster, cheaper, and more explainable)
- No payment gateways or billing systems
- No paid cloud services required to run or demo locally

## Tech Stack (Zero-Cost / Local-First)

| Layer | Technology |
| --- | --- |
| Backend / Core Engine | Python, FastAPI, SQLAlchemy, Pandas, SciPy, Scikit-learn |
| Database | PostgreSQL |
| Async Queue & Scheduler | Redis, Celery (Worker + Beat) |
| Object Storage | MinIO (local S3-compatible) |
| Frontend | React + Vite |
| DevOps | Docker & Docker Compose |

## Planned Project Structure

```text
data-pipeline-monitor/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/routes/         # datasets, pipelines, executions, alerts
│   │   ├── core/               # independent engine: ingestion, profiling, validation, drift, reporting
│   │   ├── services/           # pipeline, execution, storage, alert services
│   │   ├── workers/            # celery_app.py, tasks.py
│   │   ├── models/
│   │   ├── schemas/
│   │   └── db/
│   ├── tests/                  # fixtures, unit, integration, e2e
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/                    # components, pages, services, hooks
│   ├── package.json
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
├── .gitignore
├── README.md
├── PROJECT_CONTEXT.md
├── ARCHITECTURE.md
└── ROADMAP.md
```

## Documentation

- [PROJECT_CONTEXT.md](./PROJECT_CONTEXT.md) — Problem scope, rules, and constraints
- [ARCHITECTURE.md](./ARCHITECTURE.md) — System design, component responsibilities, and data flow
- [ROADMAP.md](./ROADMAP.md) — Phased implementation plan and completion criteria

## Current Status

Repository reset and initialized with project documentation and base requirements. No application code has been implemented yet.

**Next step:** Phase 1 — Standalone Core Quality Engine (`ingestion`, `profiling`, `validation`, `reporting`) with unit tests.
