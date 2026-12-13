"""Notificaciones: bandeja interna, preferencias, historial de envíos y estado del motor."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, update

from app.api.deps import TenantContext, get_tenant_context, request_meta, require
from app.core.errors import NotFoundError
from app.models import NotificationPreference, NotificationQueue, Obligation, SystemSetting, User
from app.schemas.common import Page
from app.schemas.notification import (
    DeliveryOut,
    EngineStatus,
    Inbox,
    InboxItem,
    PreferencesIn,
    PreferencesOut,
    RunResult,
    UnreadCount,
)
from app.security.rbac import Perm
from app.services import audit_service
from app.services.context import RequestMeta
from app.services.notification_engine import process_tenant

router = APIRouter(prefix="/notifications", tags=["notificaciones"])


def _mine(ctx: TenantContext):
    return (
        NotificationQueue.tenant_id == ctx.tenant_id,
        NotificationQueue.recipient_id == ctx.user.id,
        NotificationQueue.channel == "in_app",
        NotificationQueue.status == "sent",
    )


def _unread(ctx: TenantContext) -> int:
    return ctx.db.scalar(
        select(func.count()).select_from(NotificationQueue).where(*_mine(ctx), NotificationQueue.read_at.is_(None))
    )


@router.get("", response_model=Inbox)
def inbox(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    ctx: TenantContext = Depends(get_tenant_context),
):
    """Notificaciones internas del usuario actual en la organización activa."""
    q = (
        select(NotificationQueue, Obligation.name, Obligation.status)
        .join(Obligation, Obligation.id == NotificationQueue.obligation_id)
        .where(*_mine(ctx), Obligation.deleted_at.is_(None))
        .order_by(NotificationQueue.created_at.desc())
        .limit(limit)
    )
    if unread_only:
        q = q.where(NotificationQueue.read_at.is_(None))
    items = [
        InboxItem(
            id=n.id,
            obligation_id=n.obligation_id,
            obligation_name=name,
            kind=n.kind,
            offset_days=n.offset_days,
            days_remaining=(n.payload or {}).get("days_remaining"),
            due_date=n.due_date,
            status=status,
            escalated=n.escalated,
            created_at=n.created_at,
            read_at=n.read_at,
        )
        for n, name, status in ctx.db.execute(q).all()
    ]
    return Inbox(items=items, unread=_unread(ctx))


@router.get("/unread-count", response_model=UnreadCount)
def unread_count(ctx: TenantContext = Depends(get_tenant_context)):
    return UnreadCount(unread=_unread(ctx))


@router.post("/{notification_id}/read", response_model=UnreadCount)
def mark_read(notification_id: uuid.UUID, ctx: TenantContext = Depends(get_tenant_context)):
    n = ctx.db.scalar(select(NotificationQueue).where(NotificationQueue.id == notification_id, *_mine(ctx)))
    if n is None:
        raise NotFoundError("Notificación no encontrada")
    if n.read_at is None:
        n.read_at = datetime.now(UTC)
        ctx.db.commit()
    return UnreadCount(unread=_unread(ctx))


@router.post("/read-all", response_model=UnreadCount)
def mark_all_read(ctx: TenantContext = Depends(get_tenant_context)):
    ctx.db.execute(
        update(NotificationQueue)
        .where(*_mine(ctx), NotificationQueue.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    ctx.db.commit()
    return UnreadCount(unread=0)


@router.get("/preferences", response_model=PreferencesOut)
def get_preferences(ctx: TenantContext = Depends(get_tenant_context)):
    pref = ctx.db.get(NotificationPreference, (ctx.tenant_id, ctx.user.id))
    return pref or PreferencesOut(email_enabled=True, in_app_enabled=True)


@router.put("/preferences", response_model=PreferencesOut)
def set_preferences(
    data: PreferencesIn, ctx: TenantContext = Depends(get_tenant_context), meta: RequestMeta = Depends(request_meta)
):
    pref = ctx.db.get(NotificationPreference, (ctx.tenant_id, ctx.user.id))
    before = {"email_enabled": pref.email_enabled, "in_app_enabled": pref.in_app_enabled} if pref else None
    if pref is None:
        pref = NotificationPreference(tenant_id=ctx.tenant_id, user_id=ctx.user.id)
        ctx.db.add(pref)
    pref.email_enabled, pref.in_app_enabled = data.email_enabled, data.in_app_enabled
    audit_service.record(
        ctx.db,
        "notifications.preferences_updated",
        tenant_id=ctx.tenant_id,
        user_id=ctx.user.id,
        entity_type="user",
        entity_id=ctx.user.id,
        before=before,
        after=data.model_dump(),
        meta=meta,
    )
    ctx.db.commit()
    return pref


@router.get("/deliveries", response_model=Page[DeliveryOut])
def deliveries(
    status: str | None = Query(default=None, pattern="^(pending|sent|failed|skipped)$"),
    channel: str | None = Query(default=None, pattern="^(email|in_app)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: TenantContext = Depends(require(Perm.ALERTS_CONFIGURE)),
):
    """Historial de envíos de la organización (solo administradores)."""
    base = (
        select(NotificationQueue, Obligation.name, User.full_name, User.email)
        .join(Obligation, Obligation.id == NotificationQueue.obligation_id)
        .join(User, User.id == NotificationQueue.recipient_id)
        .where(NotificationQueue.tenant_id == ctx.tenant_id)
    )
    if status:
        base = base.where(NotificationQueue.status == status)
    if channel:
        base = base.where(NotificationQueue.channel == channel)
    total = ctx.db.scalar(select(func.count()).select_from(base.subquery()))
    rows = ctx.db.execute(
        base.order_by(NotificationQueue.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    items = [
        DeliveryOut(
            id=n.id,
            obligation_id=n.obligation_id,
            obligation_name=oname,
            recipient_name=uname,
            recipient_email=email,
            channel=n.channel,
            kind=n.kind,
            offset_days=n.offset_days,
            due_date=n.due_date,
            escalated=n.escalated,
            status=n.status,
            attempts=n.attempts,
            scheduled_for=n.scheduled_for,
            sent_at=n.sent_at,
            last_error=n.last_error,
            created_at=n.created_at,
        )
        for n, oname, uname, email in rows
    ]
    return Page[DeliveryOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/engine", response_model=EngineStatus)
def engine_status(ctx: TenantContext = Depends(require(Perm.ALERTS_CONFIGURE))):
    """Última ejecución global del motor y correos pendientes o fallidos de esta organización."""
    s = ctx.db.get(SystemSetting, "expiry_engine.last_run")
    v = s.value if s else {}

    def count(st: str) -> int:
        return ctx.db.scalar(
            select(func.count())
            .select_from(NotificationQueue)
            .where(
                NotificationQueue.tenant_id == ctx.tenant_id,
                NotificationQueue.channel == "email",
                NotificationQueue.status == st,
            )
        )

    return EngineStatus(
        last_run_at=datetime.fromisoformat(v["at"]) if v.get("at") else None,
        tenants=v.get("tenants"),
        status_changes=v.get("status_changes"),
        queued=v.get("queued"),
        errors=v.get("errors"),
        pending_emails=count("pending"),
        failed_emails=count("failed"),
    )


@router.post("/engine/run", response_model=RunResult)
def run_now(ctx: TenantContext = Depends(require(Perm.ALERTS_CONFIGURE)), meta: RequestMeta = Depends(request_meta)):
    """Ejecuta el motor solo para la organización activa. Es idempotente: no duplica avisos."""
    changes, queued = process_tenant(ctx.db, ctx.tenant, datetime.now(UTC))
    audit_service.record(
        ctx.db,
        "notifications.engine_run",
        tenant_id=ctx.tenant_id,
        user_id=ctx.user.id,
        entity_type="tenant",
        entity_id=ctx.tenant_id,
        after={"status_changes": changes, "queued": queued},
        meta=meta,
    )
    ctx.db.commit()
    return RunResult(status_changes=changes, queued=queued)
