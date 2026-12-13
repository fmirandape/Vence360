import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.obligation import PersonRef, Ref


class RenewalIn(BaseModel):
    new_due_date: date | None = Field(
        default=None, description="Si se omite, se calcula con la periodicidad de la obligación"
    )
    renewed_on: date | None = Field(default=None, description="Por defecto, hoy en la zona horaria de la empresa")
    actual_cost: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    currency: str = Field(default="COP", pattern=r"^[A-Z]{3}$")
    provider: str | None = Field(default=None, max_length=160)
    reference: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=5000)


class RenewalOut(BaseModel):
    id: uuid.UUID
    obligation_id: uuid.UUID
    previous_due_date: date
    new_due_date: date
    renewed_on: date
    actual_cost: Decimal | None
    currency: str
    provider: str | None
    reference: str | None
    notes: str | None
    renewed_by: PersonRef | None
    created_at: datetime


class RenewalListItem(RenewalOut):
    obligation_name: str
    category: Ref


class RenewalSuggestion(BaseModel):
    current_due_date: date
    periodicity: str
    suggested_due_date: date | None


class RenewalPage(BaseModel):
    items: list[RenewalListItem]
    total: int
    page: int
    page_size: int
    total_cost_cop: Decimal
