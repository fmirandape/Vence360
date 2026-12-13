"""Categorías, sedes y áreas por organización."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import DEFAULT_CATEGORIES, Category, Department, Location
from app.schemas.catalog import CatalogIn, CatalogUpdate
from app.services import audit_service
from app.services.context import RequestMeta

KINDS: dict[str, tuple[type, str]] = {
    "categories": (Category, "categoría"),
    "locations": (Location, "sede"),
    "departments": (Department, "área"),
}
_FIELDS = {
    Category: {"name", "icon"},
    Location: {"name", "address", "city"},
    Department: {"name"},
}


def seed_default_categories(db: Session, tenant_id: uuid.UUID) -> None:
    for name, icon in DEFAULT_CATEGORIES:
        db.add(Category(tenant_id=tenant_id, name=name, icon=icon, is_default=True))


def list_items(db: Session, tenant_id: uuid.UUID, model, include_inactive: bool) -> list:
    q = select(model).where(model.tenant_id == tenant_id)
    if not include_inactive:
        q = q.where(model.is_active.is_(True))
    return list(db.scalars(q.order_by(func.lower(model.name))).all())


def get_item(db: Session, tenant_id: uuid.UUID, model, item_id: uuid.UUID, label: str):
    item = db.scalar(select(model).where(model.id == item_id, model.tenant_id == tenant_id))
    if item is None:
        raise NotFoundError(f"No encontramos la {label}")
    return item


def create_item(db: Session, tenant_id, user_id, model, label: str, data: CatalogIn, meta: RequestMeta):
    values = {k: v for k, v in data.model_dump().items() if k in _FIELDS[model]}
    values["name"] = values["name"].strip()
    item = model(tenant_id=tenant_id, **values)
    db.add(item)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"Ya existe una {label} con ese nombre", code="duplicate_name") from exc
    audit_service.record(
        db,
        f"{model.__tablename__}.created",
        tenant_id=tenant_id,
        user_id=user_id,
        entity_type=model.__tablename__,
        entity_id=item.id,
        after=values,
        meta=meta,
    )
    db.commit()
    return item


def update_item(db: Session, tenant_id, user_id, model, label: str, item_id, data: CatalogUpdate, meta: RequestMeta):
    item = get_item(db, tenant_id, model, item_id, label)
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if k in _FIELDS[model] | {"is_active"}}
    before = {k: getattr(item, k) for k in changes}
    for k, v in changes.items():
        setattr(item, k, v.strip() if isinstance(v, str) and k == "name" else v)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"Ya existe una {label} con ese nombre", code="duplicate_name") from exc
    audit_service.record(
        db,
        f"{model.__tablename__}.updated",
        tenant_id=tenant_id,
        user_id=user_id,
        entity_type=model.__tablename__,
        entity_id=item.id,
        before=before,
        after=changes,
        meta=meta,
    )
    db.commit()
    return item
