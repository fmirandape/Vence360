"""Auditoría de la organización: consulta con filtros y exportación CSV (solo lectura)."""

import csv
import io
import json
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import Select, String, cast, func, or_, select

from app.api.deps import TenantContext, request_meta, require
from app.core.errors import ForbiddenError
from app.models import AuditLog, User
from app.schemas.audit import AuditItem
from app.schemas.common import Page
from app.security.rbac import Perm, has_permission
from app.services import audit_service
from app.services.context import RequestMeta
from app.services.obligation_service import safe_cell

router = APIRouter(prefix="/audit", tags=["auditoría"])

MAX_EXPORT = 10_000


class AuditFilters:
    def __init__(
        self,
        action: str | None = Query(default=None, max_length=60, description="Acción exacta o prefijo terminado en '.'"),
        user_id: uuid.UUID | None = None,
        entity_type: str | None = Query(default=None, max_length=60),
        entity_id: str | None = Query(default=None, max_length=64),
        result: str | None = Query(default=None, pattern="^(success|failure|denied)$"),
        q: str | None = Query(default=None, max_length=100, description="Busca en acción, entidad y valores"),
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ):
        params = dict(locals())
        params.pop("self")
        self.__dict__.update(params)

    def apply(self, stmt: Select, tenant_id: uuid.UUID) -> Select:
        stmt = stmt.where(AuditLog.tenant_id == tenant_id)
        if self.action:
            stmt = stmt.where(
                AuditLog.action.startswith(self.action) if self.action.endswith(".") else AuditLog.action == self.action
            )
        if self.user_id:
            stmt = stmt.where(AuditLog.user_id == self.user_id)
        if self.entity_type:
            stmt = stmt.where(AuditLog.entity_type == self.entity_type)
        if self.entity_id:
            stmt = stmt.where(AuditLog.entity_id == self.entity_id)
        if self.result:
            stmt = stmt.where(AuditLog.result == self.result)
        if self.q:
            like = f"%{self.q.strip()}%"
            stmt = stmt.where(
                or_(
                    AuditLog.action.ilike(like),
                    AuditLog.entity_type.ilike(like),
                    cast(AuditLog.before, String).ilike(like),
                    cast(AuditLog.after, String).ilike(like),
                )
            )
        if self.date_from:
            stmt = stmt.where(AuditLog.created_at >= self.date_from)
        if self.date_to:
            stmt = stmt.where(AuditLog.created_at <= self.date_to)
        return stmt


def _base():
    return select(AuditLog, User.full_name, User.email).outerjoin(User, User.id == AuditLog.user_id)


def _item(log: AuditLog, name: str | None, email: str | None) -> AuditItem:
    return AuditItem(
        **AuditItem.model_validate(log).model_dump(exclude={"user_name", "user_email"}),
        user_name=name,
        user_email=email,
    )


@router.get("", response_model=Page[AuditItem])
def list_audit(
    f: AuditFilters = Depends(),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    ctx: TenantContext = Depends(require(Perm.AUDIT_READ)),
):
    stmt = f.apply(_base(), ctx.tenant_id)
    total = ctx.db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = ctx.db.execute(stmt.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
    return Page(items=[_item(*r) for r in rows.all()], total=total, page=page, page_size=page_size)


@router.get("/actions", response_model=list[str])
def actions(ctx: TenantContext = Depends(require(Perm.AUDIT_READ))):
    """Acciones registradas en la organización (para el filtro)."""
    return list(
        ctx.db.scalars(
            select(AuditLog.action).where(AuditLog.tenant_id == ctx.tenant_id).distinct().order_by(AuditLog.action)
        )
    )


@router.get("/export.csv", response_class=Response, summary="Exporta la auditoría filtrada a CSV")
def export(
    f: AuditFilters = Depends(),
    ctx: TenantContext = Depends(require(Perm.AUDIT_READ)),
    meta: RequestMeta = Depends(request_meta),
):
    if not has_permission(ctx.role, Perm.EXPORT):
        raise ForbiddenError("No tienes permiso para exportar")
    rows = ctx.db.execute(f.apply(_base(), ctx.tenant_id).order_by(AuditLog.created_at.desc()).limit(MAX_EXPORT)).all()
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(
        [
            "Fecha (UTC)",
            "Acción",
            "Resultado",
            "Usuario",
            "Correo",
            "Entidad",
            "ID entidad",
            "Antes",
            "Después",
            "IP",
            "Correlación",
        ]
    )
    for log, name, email in rows:
        w.writerow(
            [
                safe_cell(log.created_at.isoformat()),
                safe_cell(log.action),
                safe_cell(log.result),
                safe_cell(name),
                safe_cell(email),
                safe_cell(log.entity_type),
                safe_cell(log.entity_id),
                safe_cell(json.dumps(log.before, ensure_ascii=False) if log.before else ""),
                safe_cell(json.dumps(log.after, ensure_ascii=False) if log.after else ""),
                safe_cell(log.ip),
                safe_cell(log.correlation_id),
            ]
        )
    audit_service.record(
        ctx.db,
        "audit.exported",
        tenant_id=ctx.tenant_id,
        user_id=ctx.user.id,
        entity_type="audit_log",
        after={
            "rows": len(rows),
            "filters": {k: str(v) for k, v in vars(f).items() if v is not None},
        },
        meta=meta,
    )
    ctx.db.commit()
    return Response(
        content="﻿" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="auditoria-vence360.csv"'},
    )
