import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from app.schemas.obligation import Ref


class CalendarItem(BaseModel):
    id: uuid.UUID
    name: str
    due_date: date
    days_remaining: int
    status: str
    criticality: str
    category: Ref
    owner_name: str | None


class CategoryCount(BaseModel):
    id: uuid.UUID
    name: str
    total: int
    at_risk: int


class MonthCount(BaseModel):
    month: str  # AAAA-MM
    total: int


class Dashboard(BaseModel):
    today: date
    total_active: int
    by_status: dict[str, int]
    by_criticality: dict[str, int]
    by_category: list[CategoryCount]
    next_12_months: list[MonthCount]
    due_next_30: int
    unassigned: int
    mine_at_risk: int
    value_due_90_cop: Decimal
    renewals_last_30: int
    renewals_cost_last_30_cop: Decimal
    upcoming: list[CalendarItem]
    overdue: list[CalendarItem]
