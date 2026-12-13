"""Indicadores del tablero y vista de calendario (solo obligaciones activas de la organización)."""

from datetime import date, timedelta

from sqlalchemy import and_, case, func, select

from app.core.errors import AppError
from app.models import Category, Obligation, ObligationRenewal, User
from app.schemas.dashboard import CalendarItem, CategoryCount, Dashboard, MonthCount
from app.schemas.obligation import Ref
from app.services.expiry import days_remaining
from app.services.obligation_service import Ctx
from app.services.periodicity import add_months

AT_RISK = ("alerta", "critico", "vencido")


def _active(ctx: Ctx):
    return (Obligation.tenant_id == ctx.tenant_id, Obligation.lifecycle == "activa", Obligation.deleted_at.is_(None))


def _items(ctx: Ctx, stmt) -> list[CalendarItem]:
    today = ctx.today
    rows = ctx.db.execute(
        stmt.add_columns(Category.id, Category.name, User.full_name)
        .join(Category, Category.id == Obligation.category_id)
        .outerjoin(User, User.id == Obligation.owner_id)
    ).all()
    return [
        CalendarItem(
            id=o.id,
            name=o.name,
            due_date=o.due_date,
            days_remaining=days_remaining(o.due_date, today),
            status=o.status,
            criticality=o.criticality,
            category=Ref(id=cid, name=cname),
            owner_name=owner,
        )
        for o, cid, cname, owner in rows
    ]


def dashboard(ctx: Ctx) -> Dashboard:
    db, today = ctx.db, ctx.today
    active = _active(ctx)

    def grouped(col) -> dict[str, int]:
        return {k: v for k, v in db.execute(select(col, func.count()).where(*active).group_by(col)).all()}

    def count(*cond) -> int:
        return db.scalar(select(func.count()).select_from(Obligation).where(*active, *cond))

    by_category = [
        CategoryCount(id=cid, name=name, total=total, at_risk=risk)
        for cid, name, total, risk in db.execute(
            select(
                Category.id,
                Category.name,
                func.count(),
                func.count().filter(Obligation.status.in_(AT_RISK)),
            )
            .join(Category, Category.id == Obligation.category_id)
            .where(*active)
            .group_by(Category.id, Category.name)
            .order_by(func.count().desc(), Category.name)
            .limit(8)
        ).all()
    ]

    first = today.replace(day=1)
    months = [add_months(first, i) for i in range(12)]
    month_col = func.to_char(Obligation.due_date, "YYYY-MM")
    per_month = dict(
        db.execute(
            select(month_col, func.count())
            .where(*active, Obligation.due_date >= first, Obligation.due_date < add_months(first, 12))
            .group_by(month_col)
        ).all()
    )

    since = today - timedelta(days=30)
    renewals = db.execute(
        select(
            func.count(),
            func.coalesce(func.sum(case((ObligationRenewal.currency == "COP", ObligationRenewal.actual_cost))), 0),
        ).where(ObligationRenewal.tenant_id == ctx.tenant_id, ObligationRenewal.renewed_on >= since)
    ).one()

    value_90 = db.scalar(
        select(func.coalesce(func.sum(Obligation.estimated_value), 0)).where(
            *active,
            Obligation.currency == "COP",
            and_(Obligation.due_date >= today, Obligation.due_date <= today + timedelta(days=90)),
        )
    )

    return Dashboard(
        today=today,
        total_active=count(),
        by_status=grouped(Obligation.status),
        by_criticality=grouped(Obligation.criticality),
        by_category=by_category,
        next_12_months=[
            MonthCount(month=m.strftime("%Y-%m"), total=per_month.get(m.strftime("%Y-%m"), 0)) for m in months
        ],
        due_next_30=count(Obligation.due_date >= today, Obligation.due_date <= today + timedelta(days=30)),
        unassigned=count(Obligation.owner_id.is_(None)),
        mine_at_risk=count(Obligation.owner_id == ctx.user_id, Obligation.status.in_(AT_RISK)),
        value_due_90_cop=value_90,
        renewals_last_30=renewals[0],
        renewals_cost_last_30_cop=renewals[1],
        upcoming=_items(
            ctx, select(Obligation).where(*active, Obligation.due_date >= today).order_by(Obligation.due_date).limit(8)
        ),
        overdue=_items(
            ctx, select(Obligation).where(*active, Obligation.due_date < today).order_by(Obligation.due_date).limit(8)
        ),
    )


def calendar(
    ctx: Ctx, start: date, end: date, category_id=None, owner_id=None, mine: bool = False
) -> list[CalendarItem]:
    if end < start:
        raise AppError("La fecha final debe ser posterior a la inicial", code="invalid_range")
    if (end - start).days > 120:
        raise AppError("El rango máximo del calendario es de 120 días", code="invalid_range")
    stmt = select(Obligation).where(*_active(ctx), Obligation.due_date >= start, Obligation.due_date <= end)
    if category_id:
        stmt = stmt.where(Obligation.category_id == category_id)
    if mine:
        stmt = stmt.where(Obligation.owner_id == ctx.user_id)
    elif owner_id:
        stmt = stmt.where(Obligation.owner_id == owner_id)
    return _items(ctx, stmt.order_by(Obligation.due_date, Obligation.name))
