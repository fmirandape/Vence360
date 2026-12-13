"""Conexión a PostgreSQL y contexto de tenant para Row Level Security.

Cada transacción fija `app.current_tenant_id` y `app.current_user_id` con
`set_config(..., true)` (equivalente a SET LOCAL). Como el valor se pierde al
terminar la transacción, un listener `after_begin` lo vuelve a aplicar a
partir de `session.info` en cada nueva transacción de la misma sesión.
"""

from collections.abc import Iterator
from uuid import UUID

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_settings = get_settings()

engine = create_engine(_settings.database_url, pool_pre_ping=True, pool_size=10, max_overflow=10)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

_GUCS = {
    "tenant_id": "app.current_tenant_id",
    "user_id": "app.current_user_id",
    "bypass_rls": "app.bypass_rls",
}


def _apply_context(session: Session, connection) -> None:
    for key, guc in _GUCS.items():
        value = session.info.get(key)
        connection.execute(
            text("SELECT set_config(:guc, :val, true)"),
            {"guc": guc, "val": "" if value is None else str(value)},
        )


@event.listens_for(Session, "after_begin")
def _after_begin(session: Session, transaction, connection) -> None:  # noqa: ARG001
    _apply_context(session, connection)


def _set(session: Session, key: str, value: str | None) -> None:
    session.info[key] = value
    if session.in_transaction():
        session.execute(
            text("SELECT set_config(:guc, :val, true)"),
            {"guc": _GUCS[key], "val": "" if value is None else value},
        )


def set_tenant_context(session: Session, tenant_id: UUID | str | None) -> None:
    _set(session, "tenant_id", str(tenant_id) if tenant_id else None)


def set_user_context(session: Session, user_id: UUID | str | None) -> None:
    _set(session, "user_id", str(user_id) if user_id else None)


def set_bypass_rls(session: Session, enabled: bool) -> None:
    """Solo para operaciones de plataforma del superadministrador, siempre auditadas."""
    _set(session, "bypass_rls", "on" if enabled else None)


def get_db() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
