"""Service layer for storing and retrieving uploaded datasets."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.core.ingestion import IngestionError, load_csv
from backend.app.models.entities import Dataset


def save_uploaded_dataset(
    db: Session,
    upload: UploadFile,
    *,
    name: str | None = None,
    upload_dir: Path | None = None,
) -> Dataset:
    """Persist an uploaded CSV file to local storage and save metadata to DB."""
    original_filename = upload.filename or "dataset.csv"
    if not original_filename.lower().endswith(".csv"):
        raise ValueError("Only CSV files are currently supported for upload.")

    target_dir = upload_dir or settings.upload_dir
    target_dir.mkdir(parents=True, exist_ok=True)

    dataset_id = str(uuid.uuid4())
    safe_name = Path(original_filename).name
    stored_path = target_dir / f"{dataset_id}_{safe_name}"

    content = upload.file.read()
    stored_path.write_bytes(content)

    row_count: int | None = None
    column_count: int | None = None
    try:
        df = load_csv(stored_path)
        row_count = int(len(df))
        column_count = int(len(df.columns))
    except IngestionError:
        # Leave counts as None; invalid files are still traceable and reported on execution.
        pass

    dataset = Dataset(
        id=dataset_id,
        name=name or Path(safe_name).stem,
        filename=safe_name,
        storage_path=str(stored_path),
        file_size_bytes=len(content),
        row_count=row_count,
        column_count=column_count,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return dataset


def list_datasets(db: Session, *, limit: int = 100) -> list[Dataset]:
    return (
        db.query(Dataset)
        .order_by(Dataset.created_at.desc())
        .limit(limit)
        .all()
    )


def get_dataset(db: Session, dataset_id: str) -> Dataset | None:
    return db.query(Dataset).filter(Dataset.id == dataset_id).first()
