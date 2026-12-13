from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk


def _now() -> datetime:
    return datetime.now(UTC)


class ContactRequest(UUIDPk, Base):
    """Solicitud de demostración o contacto desde la landing (dato de la plataforma, sin tenant)."""

    __tablename__ = "contact_requests"
    __table_args__ = (Index("ix_contact_requests_created", "created_at"),)

    kind: Mapped[str] = mapped_column(String(10))  # demo|contacto
    name: Mapped[str] = mapped_column(String(160))
    company: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(40))
    sector: Mapped[str | None] = mapped_column(String(80))
    company_size: Mapped[str | None] = mapped_column(String(20))
    message: Mapped[str | None] = mapped_column(Text)
    accept_privacy: Mapped[bool] = mapped_column(Boolean)
    privacy_version: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(12), default="nuevo")  # nuevo|contactado|descartado
    ip: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)
