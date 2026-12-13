from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select

from app.api.deps import TenantContext, require
from app.models import AuditLog
from app.schemas.audit import AuditOut
from app.schemas.common import Page
from app.security.rbac import Perm

router = APIRouter(prefix="/audit", tags=["auditoría"])


@router.get("", response_model=Page[AuditOut])
def list_audit(
    ctx: TenantContext = Depends(require(Perm.AUDIT_READ)),
    action: str | None = Query(default=None, max_length=60),
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
):
    q = select(AuditLog).where(AuditLog.tenant_id == ctx.tenant_id)
    if action:
        q = q.where(AuditLog.action == action)
    if date_from:
        q = q.where(AuditLog.created_at >= date_from)
    if date_to:
        q = q.where(AuditLog.created_at <= date_to)
    total = ctx.db.scalar(select(func.count()).select_from(q.subquery()))
    items = ctx.db.scalars(q.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return Page(items=items, total=total, page=page, page_size=page_size)
