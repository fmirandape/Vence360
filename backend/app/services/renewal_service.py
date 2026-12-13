"""Renovaciones: conservan el vencimiento anterior, mueven la fecha y recalculan estado y alertas.

Los avisos pendientes de la fecha anterior se omiten solos en la entrega (la clave del aviso incluye
la fecha de vencimiento) y el motor genera los nuevos hitos para la fecha renovada.
"""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select

from app.core.errors import ConflictError
from app.models import Category, Obligation, ObligationRenewal, ObligationStatusHistory
from app.schemas.obligation import PersonRef, Ref
from app.schemas.renewal import RenewalIn, RenewalListItem, RenewalOut, RenewalSuggestion
from app.services import audit_service
from app.services.expiry import compute_status
from app.services.obligation_service import Ctx, _invalid, get
from app.services.periodicity import next_due


def _fmt(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _anchor_day(ctx: Ctx, o: Obligation) -> int:
    """Día original del vencimiento: evita que 31-ene → 28-feb → 28-mar arrastre el día 28."""
    first = ctx.db.scalar(
        select(ObligationRenewal.previous_due_date)
        .where(ObligationRenewal.tenant_id == ctx.tenant_id, ObligationRenewal.obligation_id == o.id)
        .order_by(ObligationRenewal.created_at)
        .limit(1)
    )
    return (first or o.due_date).day


def suggestion(ctx: Ctx, obligation_id: uuid.UUID) -> RenewalSuggestion:
    o = get(ctx, obligation_id)
    nd = next_due(o.due_date, o.periodicity, o.custom_interval_days, _anchor_day(ctx, o))
    return RenewalSuggestion(current_due_date=o.due_date, periodicity=o.periodicity, suggested_due_date=nd)


def _out(r: ObligationRenewal) -> RenewalOut:
    u = r.renewer
    return RenewalOut(
        id=r.id,
        obligation_id=r.obligation_id,
        previous_due_date=r.previous_due_date,
        new_due_date=r.new_due_date,
        renewed_on=r.renewed_on,
        actual_cost=r.actual_cost,
        currency=r.currency,
        provider=r.provider,
        reference=r.reference,
        notes=r.notes,
        created_at=r.created_at,
        renewed_by=PersonRef(id=u.id, full_name=u.full_name, email=u.email) if u else None,
    )


def renew(ctx: Ctx, obligation_id: uuid.UUID, data: RenewalIn) -> ObligationRenewal:
    o = get(ctx, obligation_id)
    if o.lifecycle != "activa":
        raise ConflictError("Solo puedes renovar obligaciones activas", code="not_active")
    today = ctx.today
    renewed_on = data.renewed_on or today
    if renewed_on > today:
        raise _invalid("renewed_on", "La fecha de renovación no puede ser futura")
    new_due = data.new_due_date or next_due(o.due_date, o.periodicity, o.custom_interval_days, _anchor_day(ctx, o))
    if new_due is None:
        raise _invalid("new_due_date", "Indica la nueva fecha de vencimiento: la obligación es de única vez")
    if new_due <= o.due_date:
        raise _invalid("new_due_date", "La nueva fecha debe ser posterior al vencimiento actual")

    previous, old_status = o.due_date, o.status
    r = ObligationRenewal(
        tenant_id=ctx.tenant_id,
        obligation_id=o.id,
        previous_due_date=previous,
        new_due_date=new_due,
        renewed_on=renewed_on,
        actual_cost=data.actual_cost,
        currency=data.currency,
        provider=data.provider,
        reference=data.reference,
        notes=data.notes,
        renewed_by=ctx.user_id,
    )
    ctx.db.add(r)
    o.due_date, o.renewal_date, o.updated_by = new_due, renewed_on, ctx.user_id
    if data.provider:
        o.provider = data.provider
    o.status = compute_status(o.due_date, today, o.lifecycle, ctx.thresholds)
    ctx.db.add(
        ObligationStatusHistory(
            tenant_id=ctx.tenant_id,
            obligation_id=o.id,
            from_status=old_status,
            to_status=o.status,
            from_lifecycle=o.lifecycle,
            to_lifecycle=o.lifecycle,
            reason=f"Renovación: {_fmt(previous)} → {_fmt(new_due)}",
            changed_by=ctx.user_id,
        )
    )
    audit_service.record(
        ctx.db,
        "obligation.renewed",
        tenant_id=ctx.tenant_id,
        user_id=ctx.user_id,
        entity_type="obligation",
        entity_id=o.id,
        before={"due_date": previous.isoformat(), "status": old_status},
        after={
            "due_date": new_due.isoformat(),
            "status": o.status,
            "renewed_on": renewed_on.isoformat(),
            "actual_cost": str(data.actual_cost) if data.actual_cost is not None else None,
        },
        meta=ctx.meta,
    )
    ctx.db.commit()
    return r


def for_obligation(ctx: Ctx, obligation_id: uuid.UUID) -> list[RenewalOut]:
    get(ctx, obligation_id)
    rows = ctx.db.scalars(
        select(ObligationRenewal)
        .where(ObligationRenewal.tenant_id == ctx.tenant_id, ObligationRenewal.obligation_id == obligation_id)
        .order_by(ObligationRenewal.created_at.desc())
    ).all()
    return [_out(r) for r in rows]


def list_all(
    ctx: Ctx, date_from: date | None, date_to: date | None, page: int, page_size: int
) -> tuple[list[RenewalListItem], int, Decimal]:
    base = (
        select(ObligationRenewal, Obligation.name, Category.id, Category.name)
        .join(Obligation, Obligation.id == ObligationRenewal.obligation_id)
        .join(Category, Category.id == Obligation.category_id)
        .where(ObligationRenewal.tenant_id == ctx.tenant_id, Obligation.deleted_at.is_(None))
    )
    if date_from:
        base = base.where(ObligationRenewal.renewed_on >= date_from)
    if date_to:
        base = base.where(ObligationRenewal.renewed_on <= date_to)
    sub = base.subquery()
    total = ctx.db.scalar(select(func.count()).select_from(sub))
    cost = ctx.db.scalar(select(func.coalesce(func.sum(sub.c.actual_cost), 0)).where(sub.c.currency == "COP"))
    rows = ctx.db.execute(
        base.order_by(ObligationRenewal.renewed_on.desc(), ObligationRenewal.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        RenewalListItem(**_out(r).model_dump(), obligation_name=name, category=Ref(id=cid, name=cname))
        for r, name, cid, cname in rows
    ]
    return items, total, Decimal(cost)
