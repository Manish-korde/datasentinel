from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_db
from backend.app.schemas.api import ExecutionResponse
from backend.app.services.pipeline_service import get_execution, list_executions

router = APIRouter(prefix="/api/executions", tags=["executions"])


@router.get("", response_model=list[ExecutionResponse])
def get_all_executions(
    pipeline_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    return list_executions(db, pipeline_id=pipeline_id, limit=limit)


@router.get("/{execution_id}", response_model=ExecutionResponse)
def get_execution_by_id(execution_id: str, db: Session = Depends(get_db)):
    execution = get_execution(db, execution_id)
    if execution is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
    return execution
