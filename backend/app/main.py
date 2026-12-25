"""FastAPI application entrypoint for DataSentinel."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.app.api.routes import datasets, executions, health, pipelines
from backend.app.config import settings
from backend.app.db.session import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Data Pipeline Reliability & Quality Monitoring Platform API.",
    lifespan=lifespan,
)

app.include_router(health.router)
app.include_router(datasets.router)
app.include_router(pipelines.router)
app.include_router(executions.router)


@app.get("/", tags=["root"])
def root() -> dict[str, object]:
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "status": "ok",
        "docs": "/docs",
        "health": "/health",
        "endpoints": {
            "datasets": "/api/datasets",
            "pipelines": "/api/pipelines",
            "executions": "/api/executions",
        },
    }
