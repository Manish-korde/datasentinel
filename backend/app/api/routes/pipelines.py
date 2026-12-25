from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_db
from backend.app.core.ingestion import IngestionError
from backend.app.schemas.api import (
    BaselineCreateRequest,
    ExecutionRequest,
    ExecutionResponse,
    PipelineCreateRequest,
    PipelineResponse,
    ScheduleUpdateRequest,
)
from backend.app.services.pipeline_service import (
    create_pending_execution,
    create_pipeline,
    delete_pipeline,
    execute_pipeline,
    get_pipeline,
    list_pipelines,
    set_pipeline_baseline,
    update_pipeline_schedule,
)

router = APIRouter(prefix="/api/pipelines", tags=["pipelines"])


@router.post("", response_model=PipelineResponse, status_code=status.HTTP_201_CREATED)
def create_new_pipeline(payload: PipelineCreateRequest, db: Session = Depends(get_db)):
    try:
        return create_pipeline(db, payload)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Pipeline with name '{payload.name}' already exists.",
        ) from exc


@router.get("", response_model=list[PipelineResponse])
def get_all_pipelines(limit: int = 100, db: Session = Depends(get_db)):
    return list_pipelines(db, limit=limit)


@router.get("/{pipeline_id}", response_model=PipelineResponse)
def get_pipeline_by_id(pipeline_id: str, db: Session = Depends(get_db)):
    pipeline = get_pipeline(db, pipeline_id)
    if pipeline is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pipeline not found.")
    return pipeline


@router.delete("/{pipeline_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_pipeline(pipeline_id: str, db: Session = Depends(get_db)):
    deleted = delete_pipeline(db, pipeline_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pipeline not found.")


@router.post("/{pipeline_id}/baseline", response_model=PipelineResponse)
def configure_baseline(
    pipeline_id: str,
    payload: BaselineCreateRequest,
    db: Session = Depends(get_db),
):
    try:
        return set_pipeline_baseline(db, pipeline_id, payload)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (IngestionError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.patch("/{pipeline_id}/schedule", response_model=PipelineResponse)
def configure_schedule(
    pipeline_id: str,
    payload: ScheduleUpdateRequest,
    db: Session = Depends(get_db),
):
    try:
        return update_pipeline_schedule(db, pipeline_id, payload)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/{pipeline_id}/execute",
    response_model=ExecutionResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_pipeline(
    pipeline_id: str,
    payload: ExecutionRequest,
    response: Response,
    async_run: bool = Query(
        default=False,
        description="When true, queues the job in Celery/Redis and returns 202 pending.",
    ),
    db: Session = Depends(get_db),
):
    try:
        if not async_run:
            return execute_pipeline(db, pipeline_id, payload.dataset_id)

        execution = create_pending_execution(db, pipeline_id, payload.dataset_id)
        try:
            from backend.app.workers.tasks import execute_pipeline_task

            task = execute_pipeline_task.delay(execution.id)
            execution.celery_task_id = task.id
            db.commit()
            db.refresh(execution)
        except Exception as exc:
            execution.status = "failed"
            execution.error_message = f"Failed to enqueue background task: {exc}"
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Celery/Redis broker is unavailable. Start Redis or run with async_run=false.",
            ) from exc

        response.status_code = status.HTTP_202_ACCEPTED
        return execution
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
