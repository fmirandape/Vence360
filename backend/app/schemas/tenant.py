import uuid
from datetime import datetime, time
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import ORMModel


class TenantOut(ORMModel):
    id: uuid.UUID
    name: str
    slug: str
    tax_id: str | None
    sector: str | None
    country: str
    timezone: str
    currency: str
    status: str
    brand_color: str | None
    created_at: datetime


class TenantUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    tax_id: str | None = Field(default=None, max_length=30)
    sector: str | None = Field(default=None, max_length=80)
    timezone: str | None = None
    brand_color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")


class TenantSettingsOut(ORMModel):
    threshold_upcoming_days: int
    threshold_alert_days: int
    threshold_critical_days: int
    alert_offsets: list[int]
    overdue_reminder_every_days: int
    send_window_start: time
    send_window_end: time


class TenantSettingsUpdate(BaseModel):
    threshold_upcoming_days: int | None = Field(default=None, ge=1, le=365)
    threshold_alert_days: int | None = Field(default=None, ge=1, le=365)
    threshold_critical_days: int | None = Field(default=None, ge=0, le=365)
    alert_offsets: list[int] | None = None
    overdue_reminder_every_days: int | None = Field(default=None, ge=0, le=90)
    send_window_start: time | None = None
    send_window_end: time | None = None

    @field_validator("alert_offsets")
    @classmethod
    def _offsets(cls, v: list[int] | None) -> list[int] | None:
        if v is None:
            return v
        if not v or len(v) > 15 or any(x < 0 or x > 365 for x in v):
            raise ValueError("Entre 1 y 15 valores, cada uno entre 0 y 365 días")
        return sorted(set(v), reverse=True)

    @model_validator(mode="after")
    def _window(self):
        if self.send_window_start and self.send_window_end and self.send_window_start >= self.send_window_end:
            raise ValueError("La hora inicial debe ser anterior a la final")
        return self


class PlanOut(ORMModel):
    code: str
    name: str
    price_monthly: Decimal
    price_yearly: Decimal
    currency: str
    max_obligations: int
    max_users: int
    features: dict


class SubscriptionOut(ORMModel):
    status: str
    billing_cycle: str
    trial_ends_at: datetime | None
    current_period_end: datetime | None
    plan: PlanOut
