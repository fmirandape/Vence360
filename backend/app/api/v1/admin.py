"""Panel SaaS mínimo para el superadministrador (se amplía en Fase 2)."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import request_meta, require_superadmin
from app.core.db import get_db
from app.core.errors import NotFoundError
from app.models import ContactRequest, Plan, Tenant, User
from app.schemas.contact import ContactRequestOut, ContactStatusIn
from app.schemas.tenant import PlanOut
from app.services import audit_service
from app.services.context import RequestMeta

router = APIRouter(prefix="/admin", tags=["administración SaaS"])


class PlatformStats(BaseModel):
    tenants_total: int
    tenants_active: int
    users_total: int


@router.get("/stats", response_model=PlatformStats)
def stats(_: User = Depends(require_superadmin), db: Session = Depends(get_db)):
    """Indicadores globales sin acceder a datos operativos de los clientes."""
    return PlatformStats(
        tenants_total=db.scalar(select(func.count()).select_from(Tenant)),
        tenants_active=db.scalar(select(func.count()).select_from(Tenant).where(Tenant.status == "active")),
        users_total=db.scalar(select(func.count()).select_from(User)),
    )


@router.get("/plans", response_model=list[PlanOut])
def plans(_: User = Depends(require_superadmin), db: Session = Depends(get_db)):
    return db.scalars(select(Plan).order_by(Plan.sort_order)).all()


class ContactPage(BaseModel):
    items: list[ContactRequestOut]
    total: int
    new_count: int


@router.get("/contact-requests", response_model=ContactPage, summary="Solicitudes de demo y contacto")
def contact_requests(
    status: Literal["nuevo", "contactado", "descartado"] | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_superadmin),
    db: Session = Depends(get_db),
):
    q = select(ContactRequest)
    if status:
        q = q.where(ContactRequest.status == status)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    items = db.scalars(q.order_by(ContactRequest.created_at.desc()).limit(limit).offset(offset)).all()
    new_count = db.scalar(select(func.count()).select_from(ContactRequest).where(ContactRequest.status == "nuevo"))
    return ContactPage(items=items, total=total, new_count=new_count)


@router.patch("/contact-requests/{request_id}", response_model=ContactRequestOut)
def update_contact_request(
    request_id: uuid.UUID,
    data: ContactStatusIn,
    user: User = Depends(require_superadmin),
    db: Session = Depends(get_db),
    meta: RequestMeta = Depends(request_meta),
):
    req = db.get(ContactRequest, request_id)
    if req is None:
        raise NotFoundError("Solicitud no encontrada")
    before = req.status
    req.status = data.status
    audit_service.record(
        db,
        "contact.status_changed",
        tenant_id=None,
        user_id=user.id,
        entity_type="contact_request",
        entity_id=req.id,
        before={"status": before},
        after={"status": data.status},
        meta=meta,
    )
    db.commit()
    return req
