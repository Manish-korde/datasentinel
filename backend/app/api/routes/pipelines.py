from fastapi import APIRouter, Depends, HTTPException, status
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
)
from backend.app.services.pipeline_service import (
    create_pipeline,
    delete_pipeline,
    execute_pipeline,
    get_pipeline,
    list_pipelines,
    set_pipeline_baseline,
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


@router.post(
    "/{pipeline_id}/execute",
    response_model=ExecutionResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_pipeline(
    pipeline_id: str,
    payload: ExecutionRequest,
    db: Session = Depends(get_db),
):
    try:
        return execute_pipeline(db, pipeline_id, payload.dataset_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
