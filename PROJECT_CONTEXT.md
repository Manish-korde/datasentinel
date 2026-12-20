# Project Context

## Product Vision

**Data Pipeline Reliability & Quality Monitoring Platform** — a local-first system that monitors incoming datasets across successive pipeline executions, detects silent data quality and distribution failures, records execution history and lineage, and alerts users when reliability degrades.

Each **pipeline** represents a configurable dataset validation workflow (rather than a full ETL transformation orchestrator).

## Problem Statement

Organizations depend on automated data pipelines to transfer, transform, and prepare data for analytics and machine learning. However, pipelines often suffer from **silent failures** — running without code errors while producing incomplete, duplicated, delayed, or statistically shifted data that breaks downstream reports and models.

## Core Feature Scope (MVP)

1. **Ingestion:** CSV, JSON, and database sources (raw uploads stored in MinIO).
2. **Scheduled Execution:** On-demand and scheduled validation runs via Celery + Redis + Celery Beat.
3. **Data Quality Checks:** Schema validation, missing value ratios, duplicate detection, row-count anomaly checks, and basic statistical profiling.
4. **Drift Detection:**
   - Schema drift: added, removed, or type-changed columns.
   - Distribution drift: statistical shifts in numeric/categorical columns (KS-test, PSI, Z-score).
5. **Observability & Tracking:** Execution history, metric trends, data lineage visualization, failure alerts (webhook/email), and recovery tracking.
6. **Optional Enhancement:** Lightweight JSON-to-plain-English 2-sentence alert explainer.

## Explicitly Out of Scope

- No RAG / document knowledge bases
- No Deep Learning models (use fast, explainable statistical tests)
- No billing, auth-as-a-service, or payment gateways
- No paid cloud services required to run or demo locally

## Key Architectural Rules

- **Decoupled Core Engine:** The quality, profiling, validation, and drift engine must work independently of FastAPI, React, Celery, PostgreSQL, and MinIO. You must be able to pass a dataset and configuration in Python and get a structured JSON result.
- **Modular Monolith:** Avoid microservices overhead. Keep clear module boundaries with one responsibility per module.
- **Incremental Development:** Implement one small, verifiable feature per task with unit tests and edge-case handling. Do not build all layers at once.
- **Zero-Cost / Local-First:** Everything runs locally via Python and Docker Compose.

## Development Workflow

1. Implement one feature at a time following `ROADMAP.md`.
2. Write unit tests covering normal cases, edge cases, and invalid inputs.
3. Verify with actual command/test output before moving on.
4. Review changes and commit working milestones cleanly.
