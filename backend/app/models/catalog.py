import uuid

from sqlalchemy import Boolean, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, UUIDPk

DEFAULT_CATEGORIES = [
    ("Contratos", "file-signature"),
    ("Licencias de software", "key-round"),
    ("Certificados SSL", "lock"),
    ("Dominios web", "globe"),
    ("Pólizas", "shield"),
    ("Seguros", "umbrella"),
    ("Impuestos", "landmark"),
    ("Permisos", "badge-check"),
    ("Certificaciones", "award"),
    ("Documentación vehicular", "car"),
    ("Mantenimientos", "wrench"),
    ("Arrendamientos", "building"),
    ("Servicios públicos", "plug"),
    ("Suscripciones", "repeat"),
    ("Obligaciones laborales", "users"),
    ("Obligaciones regulatorias", "scale"),
    ("Otros", "folder"),
]


class _TenantCatalog(UUIDPk, Timestamps):
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Category(_TenantCatalog, Base):
    __tablename__ = "categories"
    __table_args__ = (Index("uq_categories_tenant_name", "tenant_id", text("lower(name)"), unique=True),)

    icon: Mapped[str | None] = mapped_column(String(40))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)


class Location(_TenantCatalog, Base):
    """Sede de la organización."""

    __tablename__ = "locations"
    __table_args__ = (Index("uq_locations_tenant_name", "tenant_id", text("lower(name)"), unique=True),)

    address: Mapped[str | None] = mapped_column(String(250))
    city: Mapped[str | None] = mapped_column(String(80))


class Department(_TenantCatalog, Base):
    """Área responsable."""

    __tablename__ = "departments"
    __table_args__ = (Index("uq_departments_tenant_name", "tenant_id", text("lower(name)"), unique=True),)
