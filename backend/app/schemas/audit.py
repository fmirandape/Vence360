import uuid
from datetime import datetime

from app.schemas.common import ORMModel


class AuditOut(ORMModel):
    id: uuid.UUID
    tenant_id: uuid.UUID | None
    user_id: uuid.UUID | None
    action: str
    entity_type: str | None
    entity_id: str | None
    before: dict | None
    after: dict | None
    result: str
    ip: str | None
    correlation_id: str | None
    created_at: datetime


class AuditItem(AuditOut):
    user_name: str | None = None
    user_email: str | None = None
