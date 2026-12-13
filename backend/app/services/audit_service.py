"""Registro de auditoría. Nunca guardar contraseñas, tokens ni secretos."""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.db import set_tenant_context
from app.core.logging import correlation_id_var
from app.models import AuditLog
from app.services.context import RequestMeta

_SENSITIVE = {"password", "password_hash", "token", "token_hash", "refresh_token", "access_token", "secret"}


def _clean(data: dict[str, Any] | None) -> dict[str, Any] | None:
    if data is None:
        return None
    return {k: ("***" if k in _SENSITIVE else v) for k, v in data.items()}


def record(
    db: Session,
    action: str,
    *,
    tenant_id: uuid.UUID | None,
    user_id: uuid.UUID | None,
    entity_type: str | None = None,
    entity_id: Any = None,
    before: dict | None = None,
    after: dict | None = None,
    result: str = "success",
    meta: RequestMeta | None = None,
) -> AuditLog:
    if tenant_id is not None and db.info.get("tenant_id") != str(tenant_id):
        set_tenant_context(db, tenant_id)
    entry = AuditLog(
        tenant_id=tenant_id,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        before=_clean(before),
        after=_clean(after),
        result=result,
        ip=meta.ip if meta else None,
        user_agent=(meta.user_agent or "")[:300] if meta else None,
        correlation_id=correlation_id_var.get(),
    )
    db.add(entry)
    return entry
