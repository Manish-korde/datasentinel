# Development Roadmap

Build sequentially in small, tested milestones. Do not integrate infrastructure before the core engine works standalone.

## Phase 1 — Core Quality Engine (Standalone)
**Goal:** Pass a CSV file and config, receive a structured JSON quality report.
- CSV ingestion with clear error handling (empty, malformed, missing file, encoding)
- Schema inspection & basic statistical profiling
- Missing value ratio check
- Duplicate row detection
- Row-count check
- Structured JSON execution report generation
- Unit tests & sample fixtures

**Exit criteria:** Standalone Python run + passing unit tests. No DB, API, Celery, or frontend required.

## Phase 2 — Schema & Quality Rules
**Goal:** Validate incoming datasets against a baseline schema and configurable thresholds.
- Baseline schema definition (JSON/Pydantic)
- Column addition, removal, and data-type change detection (schema drift)
- Configurable pass/warn/fail thresholds
- Severity levels for every failed check
- Unit tests covering edge cases

## Phase 3 — Statistical Drift Detection
**Goal:** Detect meaningful distribution shifts even when schema and basic quality pass.
- Reference dataset comparison
- Two-sample KS-test for numeric columns
- Population Stability Index (PSI)
- Z-score / summary shift checks
- False-positive evaluation on stable vs. drifted synthetic datasets
- Unit tests verifying sensitivity and stability

## Phase 4 — FastAPI & PostgreSQL
**Goal:** Persist pipelines, reference schemas, and execution history behind a REST API.
- Database schema & migrations (SQLAlchemy + Alembic)
- Dataset upload endpoint
- Pipeline CRUD & configuration endpoints
- Synchronous execution endpoint (for initial testing)
- Execution history & report retrieval endpoints
- Integration tests

## Phase 5 — Background Processing
**Goal:** Move execution to asynchronous, scheduled jobs.
- Redis + Celery worker setup
- Async validation & drift task
- Execution status lifecycle (`pending` → `running` → `passed`/`warning`/`failed`)
- Celery Beat recurring schedules

## Phase 6 — React Dashboard & MinIO
**Goal:** Visual monitoring interface backed by object storage.
- MinIO integration for storing raw datasets and reference snapshots
- Dataset upload UI
- Pipeline health overview & quality scorecards
- Execution history & metric trend views
- Drift distribution comparison charts
- Data lineage visualization

## Phase 7 — Alerts, Recovery & Final Deployment
**Goal:** Complete end-to-end local Docker Compose platform.
- Webhook/email alert service for failures and drift
- Failure investigation & recovery tracking across runs
- Full `docker-compose.yml` bringing up all services
- End-to-end verification tests
- Demo walkthrough & updated README
