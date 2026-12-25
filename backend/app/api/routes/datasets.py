from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_db
from backend.app.schemas.api import DatasetResponse
from backend.app.services.dataset_service import (
    get_dataset,
    list_datasets,
    save_uploaded_dataset,
)

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


@router.post("/upload", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
def upload_dataset(
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    db: Session = Depends(get_db),
):
    try:
        return save_uploaded_dataset(db, file, name=name)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("", response_model=list[DatasetResponse])
def get_all_datasets(limit: int = 100, db: Session = Depends(get_db)):
    return list_datasets(db, limit=limit)


@router.get("/{dataset_id}", response_model=DatasetResponse)
def get_dataset_by_id(dataset_id: str, db: Session = Depends(get_db)):
    dataset = get_dataset(db, dataset_id)
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    return dataset
