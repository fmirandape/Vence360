import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import ORMModel

Periodicity = Literal[
    "unica", "semanal", "mensual", "bimestral", "trimestral", "semestral", "anual", "bienal", "personalizada"
]
Criticality = Literal["baja", "media", "alta", "critica"]


def _clean_tags(v: list[str] | None) -> list[str] | None:
    if v is None:
        return v
    tags = []
    for t in v:
        t = t.strip()
        if t and t.lower() not in [x.lower() for x in tags]:
            tags.append(t[:40])
    if len(tags) > 15:
        raise ValueError("Máximo 15 etiquetas")
    return tags


def _clean_offsets(v: list[int] | None) -> list[int] | None:
    if v is None:
        return v
    if not v or len(v) > 15 or any(x < 0 or x > 365 for x in v):
        raise ValueError("Entre 1 y 15 valores, cada uno entre 0 y 365 días")
    return sorted(set(v), reverse=True)


class _ObligationFields(BaseModel):
    code: str | None = Field(default=None, max_length=40)
    name: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    category_id: uuid.UUID
    subcategory: str | None = Field(default=None, max_length=120)
    location_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    owner_id: uuid.UUID | None = None
    backup_owner_id: uuid.UUID | None = None
    provider: str | None = Field(default=None, max_length=160)
    start_date: date | None = None
    due_date: date
    renewal_date: date | None = None
    periodicity: Periodicity = "unica"
    custom_interval_days: int | None = Field(default=None, ge=1, le=3650)
    criticality: Criticality = "media"
    estimated_value: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    currency: str = Field(default="COP", pattern=r"^[A-Z]{3}$")
    consequences: str | None = Field(default=None, max_length=5000)
    notes: str | None = Field(default=None, max_length=5000)
    tags: list[str] = Field(default_factory=list)
    alert_offsets: list[int] | None = None

    @field_validator("tags")
    @classmethod
    def _tags(cls, v):
        return _clean_tags(v)

    @field_validator("alert_offsets")
    @classmethod
    def _offsets(cls, v):
        return _clean_offsets(v)


class ObligationCreate(_ObligationFields):
    @model_validator(mode="after")
    def _check(self):
        _validate_dates_and_owners(
            self.start_date,
            self.due_date,
            self.periodicity,
            self.custom_interval_days,
            self.owner_id,
            self.backup_owner_id,
        )
        return self


class ObligationUpdate(BaseModel):
    """Actualización parcial: solo se cambian los campos enviados."""

    code: str | None = Field(default=None, max_length=40)
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    category_id: uuid.UUID | None = None
    subcategory: str | None = Field(default=None, max_length=120)
    location_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    owner_id: uuid.UUID | None = None
    backup_owner_id: uuid.UUID | None = None
    provider: str | None = Field(default=None, max_length=160)
    start_date: date | None = None
    due_date: date | None = None
    renewal_date: date | None = None
    periodicity: Periodicity | None = None
    custom_interval_days: int | None = Field(default=None, ge=1, le=3650)
    criticality: Criticality | None = None
    estimated_value: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    consequences: str | None = Field(default=None, max_length=5000)
    notes: str | None = Field(default=None, max_length=5000)
    tags: list[str] | None = None
    alert_offsets: list[int] | None = None

    @field_validator("tags")
    @classmethod
    def _tags(cls, v):
        return _clean_tags(v)

    @field_validator("alert_offsets")
    @classmethod
    def _offsets(cls, v):
        return _clean_offsets(v)


def _validate_dates_and_owners(start, due, periodicity, interval, owner, backup) -> None:
    if start and due and start > due:
        raise ValueError("La fecha de inicio no puede ser posterior al vencimiento")
    if periodicity == "personalizada" and not interval:
        raise ValueError("Indica cada cuántos días se repite la obligación personalizada")
    if owner and backup and owner == backup:
        raise ValueError("El responsable suplente debe ser distinto del principal")


class Ref(BaseModel):
    id: uuid.UUID
    name: str


class PersonRef(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str


class ObligationOut(ORMModel):
    id: uuid.UUID
    code: str | None
    name: str
    description: str | None
    category: Ref
    subcategory: str | None
    location: Ref | None
    department: Ref | None
    owner: PersonRef | None
    backup_owner: PersonRef | None
    provider: str | None
    start_date: date | None
    due_date: date
    renewal_date: date | None
    periodicity: str
    custom_interval_days: int | None
    criticality: str
    lifecycle: str
    status: str
    days_remaining: int
    estimated_value: Decimal | None
    currency: str
    consequences: str | None
    notes: str | None
    tags: list[str]
    alert_offsets: list[int] | None
    created_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


class CommentOut(ORMModel):
    id: uuid.UUID
    body: str
    author: PersonRef | None
    created_at: datetime


class HistoryOut(ORMModel):
    id: uuid.UUID
    from_status: str | None
    to_status: str
    from_lifecycle: str | None
    to_lifecycle: str
    reason: str | None
    changed_by: uuid.UUID | None
    changed_at: datetime


class LifecycleAction(BaseModel):
    reason: str | None = Field(default=None, max_length=200)


class BulkAction(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1, max_length=200)
    action: Literal["archive", "assign_owner", "change_category"]
    owner_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _check(self):
        if self.action == "assign_owner" and not self.owner_id:
            raise ValueError("Indica el responsable")
        if self.action == "change_category" and not self.category_id:
            raise ValueError("Indica la categoría")
        return self


class BulkResult(BaseModel):
    updated: int


class ObligationSummary(BaseModel):
    total: int
    by_status: dict[str, int]
