"""Módulo central: obligaciones de una organización."""

import csv
import io
import uuid
from collections.abc import Iterable
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import Select, String, cast, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, NotFoundError, PlanLimitError
from app.models import (
    Category,
    Department,
    Location,
    Obligation,
    ObligationComment,
    ObligationStatusHistory,
    Tenant,
    TenantMembership,
    TenantSettings,
)
from app.schemas.obligation import (
    BulkAction,
    CommentOut,
    ObligationCreate,
    ObligationOut,
    ObligationUpdate,
    PersonRef,
    Ref,
)
from app.services import audit_service, user_service
from app.services.context import RequestMeta
from app.services.expiry import Thresholds, compute_status, days_remaining, today_in

AUDITED_FIELDS = (
    "code",
    "name",
    "category_id",
    "subcategory",
    "location_id",
    "department_id",
    "owner_id",
    "backup_owner_id",
    "provider",
    "start_date",
    "due_date",
    "renewal_date",
    "periodicity",
    "custom_interval_days",
    "criticality",
    "estimated_value",
    "currency",
    "tags",
    "alert_offsets",
    "lifecycle",
    "status",
)
SORTS = {
    "due_date": Obligation.due_date,
    "name": func.lower(Obligation.name),
    "created_at": Obligation.created_at,
    "criticality": Obligation.criticality,
    "status": Obligation.status,
}


class Ctx:
    """Contexto mínimo de una operación: sesión, organización, usuario y metadatos."""

    def __init__(self, db: Session, tenant: Tenant, user_id: uuid.UUID, meta: RequestMeta | None = None):
        self.db = db
        self.tenant = tenant
        self.user_id = user_id
        self.meta = meta
        self._t: Thresholds | None = None

    @property
    def tenant_id(self) -> uuid.UUID:
        return self.tenant.id

    @property
    def today(self) -> date:
        return today_in(self.tenant.timezone)

    @property
    def thresholds(self) -> Thresholds:
        if self._t is None:
            st = self.db.get(TenantSettings, self.tenant_id)
            self._t = (
                Thresholds(st.threshold_upcoming_days, st.threshold_alert_days, st.threshold_critical_days)
                if st
                else Thresholds()
            )
        return self._t


def _jsonable(v):
    if isinstance(v, date | datetime | uuid.UUID | Decimal):
        return str(v)
    return v


def _snapshot(o: Obligation) -> dict:
    return {f: _jsonable(getattr(o, f)) for f in AUDITED_FIELDS}


def _diff(before: dict, after: dict) -> tuple[dict, dict]:
    keys = [k for k in after if before.get(k) != after.get(k)]
    return {k: before.get(k) for k in keys}, {k: after[k] for k in keys}


def to_out(o: Obligation, today: date) -> ObligationOut:
    def person(u):
        return PersonRef(id=u.id, full_name=u.full_name, email=u.email) if u else None

    def ref(x):
        return Ref(id=x.id, name=x.name) if x else None

    return ObligationOut(
        id=o.id,
        code=o.code,
        name=o.name,
        description=o.description,
        category=ref(o.category),
        subcategory=o.subcategory,
        location=ref(o.location),
        department=ref(o.department),
        owner=person(o.owner),
        backup_owner=person(o.backup_owner),
        provider=o.provider,
        start_date=o.start_date,
        due_date=o.due_date,
        renewal_date=o.renewal_date,
        periodicity=o.periodicity,
        custom_interval_days=o.custom_interval_days,
        criticality=o.criticality,
        lifecycle=o.lifecycle,
        status=o.status,
        days_remaining=days_remaining(o.due_date, today),
        estimated_value=o.estimated_value,
        currency=o.currency,
        consequences=o.consequences,
        notes=o.notes,
        tags=list(o.tags or []),
        alert_offsets=o.alert_offsets,
        created_by=o.created_by,
        created_at=o.created_at,
        updated_at=o.updated_at,
    )


# --------------------------------------------------------------------------- validaciones


def _invalid(field: str, msg: str) -> AppError:
    err = AppError(msg, code="validation_error", details=[{"loc": ["body", field], "msg": msg}])
    err.status_code = 422
    return err


def _validate_refs(ctx: Ctx, values: dict) -> None:
    """Las FK no respetan RLS: se valida explícitamente que cada referencia sea de la organización."""
    db, tid = ctx.db, ctx.tenant_id
    checks = (
        ("category_id", Category, "La categoría no existe"),
        ("location_id", Location, "La sede no existe"),
        ("department_id", Department, "El área no existe"),
    )
    for field, model, msg in checks:
        ref_id = values.get(field)
        if ref_id is not None:
            ok = db.scalar(
                select(model.id).where(model.id == ref_id, model.tenant_id == tid, model.is_active.is_(True))
            )
            if ok is None:
                raise _invalid(field, msg)
    for field in ("owner_id", "backup_owner_id"):
        uid = values.get(field)
        if uid is not None:
            ok = db.scalar(
                select(TenantMembership.id).where(
                    TenantMembership.tenant_id == tid,
                    TenantMembership.user_id == uid,
                    TenantMembership.status == "active",
                )
            )
            if ok is None:
                raise _invalid(field, "La persona no pertenece a la organización")


def _check_plan_limit(ctx: Ctx, adding: int = 1) -> None:
    sub = user_service.current_subscription(ctx.db, ctx.tenant_id)
    active = ctx.db.scalar(
        select(func.count())
        .select_from(Obligation)
        .where(Obligation.tenant_id == ctx.tenant_id, Obligation.lifecycle == "activa", Obligation.deleted_at.is_(None))
    )
    if active + adding > sub.plan.max_obligations:
        raise PlanLimitError(
            f"Tu plan {sub.plan.name} permite {sub.plan.max_obligations} obligaciones activas. "
            "Archiva alguna o cambia de plan."
        )


def _record_transition(ctx: Ctx, o: Obligation, old_status, old_lifecycle, reason: str | None) -> None:
    if old_status != o.status or old_lifecycle != o.lifecycle:
        ctx.db.add(
            ObligationStatusHistory(
                tenant_id=ctx.tenant_id,
                obligation_id=o.id,
                from_status=old_status,
                to_status=o.status,
                from_lifecycle=old_lifecycle,
                to_lifecycle=o.lifecycle,
                reason=reason,
                changed_by=ctx.user_id,
            )
        )


def _refresh_status(ctx: Ctx, o: Obligation) -> None:
    o.status = compute_status(o.due_date, ctx.today, o.lifecycle, ctx.thresholds)


def _flush(ctx: Ctx) -> None:
    try:
        ctx.db.flush()
    except IntegrityError as exc:
        ctx.db.rollback()
        if "uq_obligations_tenant_code" in str(exc.orig):
            raise ConflictError("Ya existe una obligación con ese código interno", code="duplicate_code") from exc
        raise


# --------------------------------------------------------------------------- consultas


def get(ctx: Ctx, obligation_id: uuid.UUID) -> Obligation:
    o = ctx.db.scalar(
        select(Obligation).where(
            Obligation.id == obligation_id, Obligation.tenant_id == ctx.tenant_id, Obligation.deleted_at.is_(None)
        )
    )
    if o is None:
        raise NotFoundError("No encontramos la obligación")
    return o


def build_query(
    ctx: Ctx,
    *,
    q: str | None = None,
    statuses: list[str] | None = None,
    lifecycle: str | None = "activa",
    category_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
    unassigned: bool = False,
    criticality: str | None = None,
    due_from: date | None = None,
    due_to: date | None = None,
    tag: str | None = None,
) -> Select:
    stmt = select(Obligation).where(Obligation.tenant_id == ctx.tenant_id, Obligation.deleted_at.is_(None))
    if lifecycle:
        stmt = stmt.where(Obligation.lifecycle == lifecycle)
    if statuses:
        stmt = stmt.where(Obligation.status.in_(statuses))
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Obligation.name).like(like),
                func.lower(func.coalesce(Obligation.code, "")).like(like),
                func.lower(func.coalesce(Obligation.provider, "")).like(like),
                func.lower(cast(Obligation.tags, String)).like(like),
            )
        )
    for col, val in (
        (Obligation.category_id, category_id),
        (Obligation.location_id, location_id),
        (Obligation.department_id, department_id),
        (Obligation.owner_id, owner_id),
        (Obligation.criticality, criticality),
    ):
        if val is not None:
            stmt = stmt.where(col == val)
    if unassigned:
        stmt = stmt.where(Obligation.owner_id.is_(None))
    if due_from:
        stmt = stmt.where(Obligation.due_date >= due_from)
    if due_to:
        stmt = stmt.where(Obligation.due_date <= due_to)
    if tag:
        stmt = stmt.where(Obligation.tags.any(tag))
    return stmt


def paginate(ctx: Ctx, stmt: Select, sort: str, order: str, page: int, page_size: int) -> tuple[list[Obligation], int]:
    total = ctx.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    col = SORTS.get(sort, Obligation.due_date)
    col = col.desc() if order == "desc" else col.asc()
    rows = (
        ctx.db.scalars(stmt.order_by(col, Obligation.id).offset((page - 1) * page_size).limit(page_size)).unique().all()
    )
    return list(rows), total


def status_summary(ctx: Ctx) -> dict[str, int]:
    rows = ctx.db.execute(
        select(Obligation.status, func.count())
        .where(Obligation.tenant_id == ctx.tenant_id, Obligation.lifecycle == "activa", Obligation.deleted_at.is_(None))
        .group_by(Obligation.status)
    ).all()
    return {s: c for s, c in rows}


# --------------------------------------------------------------------------- escritura


def create(ctx: Ctx, data: ObligationCreate) -> Obligation:
    values = data.model_dump()
    values["code"] = (values.get("code") or "").strip() or None
    values["name"] = values["name"].strip()
    _validate_refs(ctx, values)
    _check_plan_limit(ctx)
    o = Obligation(
        tenant_id=ctx.tenant_id, created_by=ctx.user_id, updated_by=ctx.user_id, lifecycle="activa", **values
    )
    _refresh_status(ctx, o)
    ctx.db.add(o)
    _flush(ctx)
    _record_transition(ctx, o, None, None, "Creación")
    audit_service.record(
        ctx.db,
        "obligation.created",
        tenant_id=ctx.tenant_id,
        user_id=ctx.user_id,
        entity_type="obligation",
        entity_id=o.id,
        after=_snapshot(o),
        meta=ctx.meta,
    )
    ctx.db.commit()
    return get(ctx, o.id)


def update(ctx: Ctx, obligation_id: uuid.UUID, data: ObligationUpdate) -> Obligation:
    o = get(ctx, obligation_id)
    if o.lifecycle != "activa":
        raise ConflictError("Restaura la obligación antes de editarla", code="not_active")
    changes = data.model_dump(exclude_unset=True)
    for required in ("name", "category_id", "due_date"):
        if required in changes and changes[required] is None:
            raise _invalid(required, "Este campo es obligatorio")
    if "code" in changes:
        changes["code"] = (changes["code"] or "").strip() or None
    _validate_refs(ctx, changes)
    merged = {
        f: changes.get(f, getattr(o, f))
        for f in ("start_date", "due_date", "periodicity", "custom_interval_days", "owner_id", "backup_owner_id")
    }
    if merged["start_date"] and merged["start_date"] > merged["due_date"]:
        raise _invalid("start_date", "La fecha de inicio no puede ser posterior al vencimiento")
    if merged["periodicity"] == "personalizada" and not merged["custom_interval_days"]:
        raise _invalid("custom_interval_days", "Indica cada cuántos días se repite la obligación personalizada")
    if merged["owner_id"] and merged["owner_id"] == merged["backup_owner_id"]:
        raise _invalid("backup_owner_id", "El responsable suplente debe ser distinto del principal")

    before = _snapshot(o)
    old_status = o.status
    for k, v in changes.items():
        setattr(o, k, v)
    o.updated_by = ctx.user_id
    _refresh_status(ctx, o)
    _flush(ctx)
    _record_transition(ctx, o, old_status, o.lifecycle, "Cambio de fecha" if "due_date" in changes else "Edición")
    b, a = _diff(before, _snapshot(o))
    if a:
        action = "obligation.owner_changed" if {"owner_id", "backup_owner_id"} & a.keys() else "obligation.updated"
        audit_service.record(
            ctx.db,
            action,
            tenant_id=ctx.tenant_id,
            user_id=ctx.user_id,
            entity_type="obligation",
            entity_id=o.id,
            before=b,
            after=a,
            meta=ctx.meta,
        )
    ctx.db.commit()
    return get(ctx, o.id)


def duplicate(ctx: Ctx, obligation_id: uuid.UUID) -> Obligation:
    src = get(ctx, obligation_id)
    _check_plan_limit(ctx)
    copy_fields = (
        "description",
        "category_id",
        "subcategory",
        "location_id",
        "department_id",
        "owner_id",
        "backup_owner_id",
        "provider",
        "start_date",
        "due_date",
        "renewal_date",
        "periodicity",
        "custom_interval_days",
        "criticality",
        "estimated_value",
        "currency",
        "consequences",
        "notes",
        "alert_offsets",
    )
    o = Obligation(
        tenant_id=ctx.tenant_id,
        name=f"{src.name} (copia)"[:200],
        code=None,
        lifecycle="activa",
        tags=list(src.tags or []),
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
        **{f: getattr(src, f) for f in copy_fields},
    )
    _refresh_status(ctx, o)
    ctx.db.add(o)
    _flush(ctx)
    _record_transition(ctx, o, None, None, "Duplicada")
    audit_service.record(
        ctx.db,
        "obligation.duplicated",
        tenant_id=ctx.tenant_id,
        user_id=ctx.user_id,
        entity_type="obligation",
        entity_id=o.id,
        after={"source_id": str(src.id)},
        meta=ctx.meta,
    )
    ctx.db.commit()
    return get(ctx, o.id)


def change_lifecycle(ctx: Ctx, obligation_id: uuid.UUID, target: str, reason: str | None) -> Obligation:
    o = get(ctx, obligation_id)
    if o.lifecycle == target:
        return o
    if target == "activa":
        _check_plan_limit(ctx)
    elif o.lifecycle != "activa":
        raise ConflictError("Solo puedes archivar o cancelar obligaciones activas", code="not_active")
    old_status, old_lifecycle = o.status, o.lifecycle
    o.lifecycle = target
    now = datetime.now(UTC)
    o.archived_at = now if target == "archivada" else None
    o.canceled_at = now if target == "cancelada" else None
    o.updated_by = ctx.user_id
    _refresh_status(ctx, o)
    _record_transition(ctx, o, old_status, old_lifecycle, reason)
    action = {"archivada": "obligation.archived", "cancelada": "obligation.canceled", "activa": "obligation.restored"}
    audit_service.record(
        ctx.db,
        action[target],
        tenant_id=ctx.tenant_id,
        user_id=ctx.user_id,
        entity_type="obligation",
        entity_id=o.id,
        before={"lifecycle": old_lifecycle},
        after={"lifecycle": target, "reason": reason},
        meta=ctx.meta,
    )
    ctx.db.commit()
    return get(ctx, o.id)


def delete(ctx: Ctx, obligation_id: uuid.UUID) -> None:
    """Eliminación lógica: se conserva para auditoría y deja de mostrarse."""
    o = get(ctx, obligation_id)
    o.deleted_at = datetime.now(UTC)
    o.updated_by = ctx.user_id
    audit_service.record(
        ctx.db,
        "obligation.deleted",
        tenant_id=ctx.tenant_id,
        user_id=ctx.user_id,
        entity_type="obligation",
        entity_id=o.id,
        before=_snapshot(o),
        meta=ctx.meta,
    )
    ctx.db.commit()


def bulk(ctx: Ctx, data: BulkAction) -> int:
    rows = (
        ctx.db.scalars(
            select(Obligation).where(
                Obligation.tenant_id == ctx.tenant_id,
                Obligation.id.in_(data.ids),
                Obligation.deleted_at.is_(None),
                Obligation.lifecycle == "activa",
            )
        )
        .unique()
        .all()
    )
    if data.action == "assign_owner":
        _validate_refs(ctx, {"owner_id": data.owner_id})
    if data.action == "change_category":
        _validate_refs(ctx, {"category_id": data.category_id})
    for o in rows:
        old_status, old_lifecycle = o.status, o.lifecycle
        if data.action == "archive":
            o.lifecycle = "archivada"
            o.archived_at = datetime.now(UTC)
            _refresh_status(ctx, o)
            _record_transition(ctx, o, old_status, old_lifecycle, "Archivado masivo")
        elif data.action == "assign_owner":
            if o.backup_owner_id == data.owner_id:
                o.backup_owner_id = None
            o.owner_id = data.owner_id
        else:
            o.category_id = data.category_id
        o.updated_by = ctx.user_id
    audit_service.record(
        ctx.db,
        f"obligation.bulk_{data.action}",
        tenant_id=ctx.tenant_id,
        user_id=ctx.user_id,
        entity_type="obligation",
        entity_id=None,
        after={
            "ids": [str(o.id) for o in rows],
            "owner_id": _jsonable(data.owner_id),
            "category_id": _jsonable(data.category_id),
        },
        meta=ctx.meta,
    )
    ctx.db.commit()
    return len(rows)


# --------------------------------------------------------------------------- comentarios e historial


def add_comment(ctx: Ctx, obligation_id: uuid.UUID, body: str) -> CommentOut:
    o = get(ctx, obligation_id)
    c = ObligationComment(tenant_id=ctx.tenant_id, obligation_id=o.id, author_id=ctx.user_id, body=body.strip())
    ctx.db.add(c)
    ctx.db.flush()
    audit_service.record(
        ctx.db,
        "obligation.commented",
        tenant_id=ctx.tenant_id,
        user_id=ctx.user_id,
        entity_type="obligation",
        entity_id=o.id,
        after={"comment_id": str(c.id)},
        meta=ctx.meta,
    )
    ctx.db.commit()
    return comments(ctx, obligation_id)[-1]


def comments(ctx: Ctx, obligation_id: uuid.UUID) -> list[CommentOut]:
    get(ctx, obligation_id)
    rows = (
        ctx.db.scalars(
            select(ObligationComment)
            .where(ObligationComment.tenant_id == ctx.tenant_id, ObligationComment.obligation_id == obligation_id)
            .order_by(ObligationComment.created_at)
        )
        .unique()
        .all()
    )
    return [
        CommentOut(
            id=c.id,
            body=c.body,
            created_at=c.created_at,
            author=PersonRef(id=c.author.id, full_name=c.author.full_name, email=c.author.email) if c.author else None,
        )
        for c in rows
    ]


def history(ctx: Ctx, obligation_id: uuid.UUID) -> list[ObligationStatusHistory]:
    get(ctx, obligation_id)
    return list(
        ctx.db.scalars(
            select(ObligationStatusHistory)
            .where(
                ObligationStatusHistory.tenant_id == ctx.tenant_id,
                ObligationStatusHistory.obligation_id == obligation_id,
            )
            .order_by(ObligationStatusHistory.changed_at)
        ).all()
    )


# --------------------------------------------------------------------------- exportación

STATUS_LABELS = {
    "vigente": "Vigente",
    "proximo": "Próximo a vencer",
    "alerta": "En alerta",
    "critico": "Crítico",
    "vencido": "Vencido",
    "inactivo": "Inactivo",
}
_DANGEROUS = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value) -> str:
    """Evita inyección de fórmulas al abrir el CSV en Excel o Google Sheets."""
    if value is None:
        return ""
    if isinstance(value, int | Decimal):
        return str(value)
    s = str(value)
    if s.startswith(_DANGEROUS):
        return "'" + s
    return s


def export_csv(ctx: Ctx, rows: Iterable[Obligation]) -> str:
    buf = io.StringIO()
    buf.write("﻿")  # BOM para que Excel reconozca UTF-8 y tildes
    w = csv.writer(buf, delimiter=";")
    w.writerow(
        [
            "Código",
            "Nombre",
            "Categoría",
            "Subcategoría",
            "Sede",
            "Área",
            "Responsable",
            "Suplente",
            "Proveedor",
            "Fecha de inicio",
            "Fecha de vencimiento",
            "Días restantes",
            "Estado",
            "Criticidad",
            "Periodicidad",
            "Valor estimado",
            "Moneda",
            "Etiquetas",
        ]
    )
    today = ctx.today
    for o in rows:
        w.writerow(
            [
                safe_cell(v)
                for v in (
                    o.code,
                    o.name,
                    o.category.name,
                    o.subcategory,
                    o.location.name if o.location else None,
                    o.department.name if o.department else None,
                    o.owner.full_name if o.owner else None,
                    o.backup_owner.full_name if o.backup_owner else None,
                    o.provider,
                    o.start_date.strftime("%d/%m/%Y") if o.start_date else None,
                    o.due_date.strftime("%d/%m/%Y"),
                    days_remaining(o.due_date, today),
                    STATUS_LABELS.get(o.status, o.status),
                    o.criticality,
                    o.periodicity,
                    o.estimated_value,
                    o.currency,
                    ", ".join(o.tags or []),
                )
            ]
        )
    return buf.getvalue()
