import uuid
from datetime import date, datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class InboxItem(BaseModel):
    id: uuid.UUID
    obligation_id: uuid.UUID
    obligation_name: str
    kind: str
    offset_days: int
    days_remaining: int | None
    due_date: date
    status: str | None
    escalated: bool
    created_at: datetime
    read_at: datetime | None


class Inbox(BaseModel):
    items: list[InboxItem]
    unread: int


class UnreadCount(BaseModel):
    unread: int


class PreferencesOut(ORMModel):
    email_enabled: bool
    in_app_enabled: bool


class PreferencesIn(BaseModel):
    email_enabled: bool
    in_app_enabled: bool


class DeliveryOut(BaseModel):
    id: uuid.UUID
    obligation_id: uuid.UUID
    obligation_name: str
    recipient_name: str
    recipient_email: str
    channel: str
    kind: str
    offset_days: int
    due_date: date
    escalated: bool
    status: str
    attempts: int
    scheduled_for: datetime
    sent_at: datetime | None
    last_error: str | None
    created_at: datetime


class EngineStatus(BaseModel):
    last_run_at: datetime | None
    tenants: int | None = None
    status_changes: int | None = None
    queued: int | None = None
    errors: int | None = None
    pending_emails: int
    failed_emails: int


class RunResult(BaseModel):
    status_changes: int
    queued: int
