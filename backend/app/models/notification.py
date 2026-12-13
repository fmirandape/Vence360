import uuid
from datetime import UTC, date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, UUIDPk


def _now() -> datetime:
    return datetime.now(UTC)


class NotificationQueue(UUIDPk, Timestamps, Base):
    """Una notificación por obligación, hito, canal y destinatario.

    `idempotency_key` es único: el motor puede ejecutarse muchas veces sin duplicar envíos.
    """

    __tablename__ = "notification_queue"
    __table_args__ = (
        Index("ix_notif_queue_due", "tenant_id", "status", "scheduled_for"),
        Index("ix_notif_queue_inbox", "tenant_id", "recipient_id", "channel", "created_at"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"))
    obligation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("obligations.id", ondelete="CASCADE")
    )
    recipient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"))
    channel: Mapped[str] = mapped_column(String(10))  # email|in_app
    kind: Mapped[str] = mapped_column(String(20))  # anticipada|vencimiento|vencida
    offset_days: Mapped[int] = mapped_column(Integer)  # días restantes del hito (negativo si vencida)
    due_date: Mapped[date] = mapped_column(Date)
    escalated: Mapped[bool] = mapped_column(Boolean, default=False)
    idempotency_key: Mapped[str] = mapped_column(String(200), unique=True)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending|sent|failed|skipped
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(500))
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)


class NotificationLog(UUIDPk, Base):
    """Registro de cada intento de entrega (éxito o error)."""

    __tablename__ = "notification_logs"
    __table_args__ = (Index("ix_notif_logs_queue", "tenant_id", "queue_id"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"))
    queue_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("notification_queue.id", ondelete="CASCADE")
    )
    attempt: Mapped[int] = mapped_column(Integer)
    result: Mapped[str] = mapped_column(String(10))  # sent|error|deferred
    detail: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, server_default=func.now())


class NotificationPreference(Timestamps, Base):
    __tablename__ = "notification_preferences"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    email_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class SystemSetting(Base):
    """Valores globales de operación (por ejemplo, la última ejecución del motor)."""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[dict] = mapped_column(JSONB, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)
