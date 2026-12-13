import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class ImportRow(BaseModel):
    row: int
    status: str  # valid|error|duplicate|imported
    errors: list[str]
    name: str | None
    due_date: str | None
    category: str | None
    obligation_id: str | None = None


class ImportJobOut(ORMModel):
    id: uuid.UUID
    filename: str
    status: str
    total_rows: int
    valid_rows: int
    error_rows: int
    duplicate_rows: int
    imported_rows: int
    created_at: datetime
    completed_at: datetime | None


class ImportPreview(ImportJobOut):
    rows: list[ImportRow]
    plan_limit: int
    active_obligations: int


class ConfirmIn(BaseModel):
    include_duplicates: bool = False
