import uuid
from datetime import time

from sqlalchemy import ARRAY, Boolean, ForeignKey, Integer, String, Time, false
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps, UUIDPk

DEFAULT_ALERT_OFFSETS = [90, 60, 30, 15, 7, 3, 1, 0]


class Tenant(UUIDPk, Timestamps, Base):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    tax_id: Mapped[str | None] = mapped_column(String(30))
    sector: Mapped[str | None] = mapped_column(String(80))
    country: Mapped[str] = mapped_column(String(2), default="CO")
    timezone: Mapped[str] = mapped_column(String(64), default="America/Bogota")
    currency: Mapped[str] = mapped_column(String(3), default="COP")
    status: Mapped[str] = mapped_column(String(20), default="active")
    brand_color: Mapped[str | None] = mapped_column(String(7))
    logo_url: Mapped[str | None] = mapped_column(String(500))
    # Entorno de demostración: datos ficticios; no se envían correos ni invitaciones
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    settings: Mapped["TenantSettings"] = relationship(back_populates="tenant", uselist=False, lazy="raise")


class TenantSettings(Timestamps, Base):
    """Configuración por organización: umbrales del motor y alertas."""

    __tablename__ = "tenant_settings"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), primary_key=True
    )
    threshold_upcoming_days: Mapped[int] = mapped_column(Integer, default=30)
    threshold_alert_days: Mapped[int] = mapped_column(Integer, default=15)
    threshold_critical_days: Mapped[int] = mapped_column(Integer, default=7)
    alert_offsets: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=lambda: list(DEFAULT_ALERT_OFFSETS))
    overdue_reminder_every_days: Mapped[int] = mapped_column(Integer, default=7)
    send_window_start: Mapped[time] = mapped_column(Time, default=time(7, 0))
    send_window_end: Mapped[time] = mapped_column(Time, default=time(19, 0))

    tenant: Mapped[Tenant] = relationship(back_populates="settings", lazy="raise")
