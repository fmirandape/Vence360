import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps, UUIDPk
from app.models.catalog import Category, Department, Location
from app.models.user import User

PERIODICITIES = (
    "unica",
    "semanal",
    "mensual",
    "bimestral",
    "trimestral",
    "semestral",
    "anual",
    "bienal",
    "personalizada",
)
CRITICALITIES = ("baja", "media", "alta", "critica")
LIFECYCLES = ("activa", "archivada", "cancelada")
STATUSES = ("vigente", "proximo", "alerta", "critico", "vencido", "inactivo")


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


class Obligation(UUIDPk, Timestamps, Base):
    __tablename__ = "obligations"
    __table_args__ = (
        CheckConstraint(_in("periodicity", PERIODICITIES), name="ck_obligations_periodicity"),
        CheckConstraint(_in("criticality", CRITICALITIES), name="ck_obligations_criticality"),
        CheckConstraint(_in("lifecycle", LIFECYCLES), name="ck_obligations_lifecycle"),
        CheckConstraint(_in("status", STATUSES), name="ck_obligations_status"),
        CheckConstraint("start_date IS NULL OR start_date <= due_date", name="ck_obligations_dates"),
        CheckConstraint(
            "periodicity <> 'personalizada' OR custom_interval_days > 0", name="ck_obligations_custom_interval"
        ),
        Index("ix_obligations_tenant_due", "tenant_id", "due_date"),
        Index("ix_obligations_tenant_status", "tenant_id", "status"),
        Index("ix_obligations_tenant_owner", "tenant_id", "owner_id"),
        Index("ix_obligations_tenant_category", "tenant_id", "category_id"),
        Index(
            "uq_obligations_tenant_code",
            "tenant_id",
            "code",
            unique=True,
            postgresql_where=text("code IS NOT NULL AND deleted_at IS NULL"),
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"))
    code: Mapped[str | None] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    category_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("categories.id"))
    subcategory: Mapped[str | None] = mapped_column(String(120))
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("locations.id", ondelete="SET NULL")
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL")
    )
    owner_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    backup_owner_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    provider: Mapped[str | None] = mapped_column(String(160))
    start_date: Mapped[date | None] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date)
    renewal_date: Mapped[date | None] = mapped_column(Date)
    periodicity: Mapped[str] = mapped_column(String(20), default="unica")
    custom_interval_days: Mapped[int | None] = mapped_column(Integer)
    criticality: Mapped[str] = mapped_column(String(10), default="media")
    lifecycle: Mapped[str] = mapped_column(String(12), default="activa")
    status: Mapped[str] = mapped_column(String(10), default="vigente")
    estimated_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3), default="COP")
    consequences: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)), default=list, server_default="{}")
    alert_offsets: Mapped[list[int] | None] = mapped_column(ARRAY(Integer))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    canceled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    category: Mapped[Category] = relationship(lazy="joined")
    location: Mapped[Location | None] = relationship(lazy="joined")
    department: Mapped[Department | None] = relationship(lazy="joined")
    owner: Mapped[User | None] = relationship(foreign_keys=[owner_id], lazy="joined")
    backup_owner: Mapped[User | None] = relationship(foreign_keys=[backup_owner_id], lazy="joined")


def _now() -> datetime:
    return datetime.now(UTC)


class ObligationComment(UUIDPk, Base):
    __tablename__ = "obligation_comments"
    __table_args__ = (Index("ix_obl_comments_obligation", "tenant_id", "obligation_id", "created_at"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"))
    obligation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("obligations.id", ondelete="CASCADE")
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, server_default=func.now())

    author: Mapped[User | None] = relationship(lazy="joined")


class ObligationStatusHistory(UUIDPk, Base):
    __tablename__ = "obligation_status_history"
    __table_args__ = (Index("ix_obl_history_obligation", "tenant_id", "obligation_id", "changed_at"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"))
    obligation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("obligations.id", ondelete="CASCADE")
    )
    from_status: Mapped[str | None] = mapped_column(String(12))
    to_status: Mapped[str] = mapped_column(String(12))
    from_lifecycle: Mapped[str | None] = mapped_column(String(12))
    to_lifecycle: Mapped[str] = mapped_column(String(12))
    reason: Mapped[str | None] = mapped_column(String(200))
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, server_default=func.now())


class ObligationRenewal(UUIDPk, Base):
    """Renovación: conserva el vencimiento anterior y registra el nuevo (solo inserción)."""

    __tablename__ = "obligation_renewals"
    __table_args__ = (
        Index("ix_obl_renewals_obligation", "tenant_id", "obligation_id", "created_at"),
        Index("ix_obl_renewals_tenant_date", "tenant_id", "renewed_on"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"))
    obligation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("obligations.id", ondelete="CASCADE")
    )
    previous_due_date: Mapped[date] = mapped_column(Date)
    new_due_date: Mapped[date] = mapped_column(Date)
    renewed_on: Mapped[date] = mapped_column(Date)
    actual_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3), default="COP")
    provider: Mapped[str | None] = mapped_column(String(160))
    reference: Mapped[str | None] = mapped_column(String(120))  # número de póliza, factura o radicado
    notes: Mapped[str | None] = mapped_column(Text)
    renewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, server_default=func.now())

    renewer: Mapped[User | None] = relationship(foreign_keys=[renewed_by], lazy="joined")
