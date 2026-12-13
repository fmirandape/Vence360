"""Motor de vencimientos y notificaciones (desacoplado de la lógica de obligaciones).

Dos procesos periódicos (Celery Beat):

1. `run_engine`: por cada organización recalcula estados en su zona horaria y encola las
   notificaciones del hito vigente de cada obligación. Es idempotente: la clave
   `obligación:vencimiento:hito:canal:destinatario` es única en `notification_queue`.
2. `dispatch`: entrega lo pendiente respetando el horario permitido, con reintentos
   exponenciales y registro de cada intento en `notification_logs`.
"""

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from html import escape
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import SessionLocal, set_tenant_context
from app.integrations.email import OutgoingEmail, send_email
from app.models import (
    NotificationLog,
    NotificationPreference,
    NotificationQueue,
    Obligation,
    ObligationStatusHistory,
    SystemSetting,
    Tenant,
    TenantMembership,
    TenantSettings,
    User,
)
from app.services.expiry import Thresholds, compute_status, days_remaining

logger = logging.getLogger("vence360.engine")

MAX_ATTEMPTS = 5
STATUS_LABELS = {
    "vigente": "Vigente",
    "proximo": "Próximo a vencer",
    "alerta": "En alerta",
    "critico": "Crítico",
    "vencido": "Vencido",
    "inactivo": "Inactivo",
}


@dataclass
class EngineResult:
    tenants: int = 0
    status_changes: int = 0
    queued: int = 0
    errors: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- reglas puras


def milestone(days: int, offsets: list[int], overdue_every: int) -> int | None:
    """Hito vigente para los días restantes.

    * Antes del vencimiento: el menor aviso configurado que ya se alcanzó (si el motor no corrió
      un día, el aviso pendiente sale al día siguiente en vez de perderse).
    * Vencida: el día 0 y luego cada `overdue_every` días (-7, -14, ...).
    """
    if days >= 0:
        reached = [o for o in offsets if o >= days]
        return min(reached) if reached else None
    if overdue_every > 0 and (-days) // overdue_every >= 1:
        return -((-days) // overdue_every) * overdue_every
    return 0 if 0 in offsets else None


def kind_for(m: int) -> str:
    return "vencida" if m < 0 else ("vencimiento" if m == 0 else "anticipada")


def next_send_time(now: datetime, tz: str, start: time, end: time) -> datetime:
    """Ahora si estamos dentro del horario permitido; si no, el próximo inicio de ventana."""
    local = now.astimezone(ZoneInfo(tz))
    if start <= local.time() < end:
        return now
    day = local.date() if local.time() < start else local.date() + timedelta(days=1)
    return datetime.combine(day, start, tzinfo=ZoneInfo(tz)).astimezone(UTC)


def idempotency_key(o: Obligation, m: int, channel: str, recipient: uuid.UUID) -> str:
    return f"{o.id}:{o.due_date.isoformat()}:{m}:{channel}:{recipient}"


# --------------------------------------------------------------------------- motor


def _active_tenants(db: Session) -> list[Tenant]:
    return list(db.scalars(select(Tenant).where(Tenant.status == "active")).all())


def process_tenant(db: Session, tenant: Tenant, now: datetime) -> tuple[int, int]:
    """Recalcula estados y encola alertas de una organización. Devuelve (cambios, encoladas)."""
    set_tenant_context(db, tenant.id)
    st = db.get(TenantSettings, tenant.id) or TenantSettings(tenant_id=tenant.id)
    t = Thresholds(st.threshold_upcoming_days or 30, st.threshold_alert_days or 15, st.threshold_critical_days or 7)
    offsets = list(st.alert_offsets or [90, 60, 30, 15, 7, 3, 1, 0])
    overdue_every = st.overdue_reminder_every_days if st.overdue_reminder_every_days is not None else 7
    today = now.astimezone(ZoneInfo(tenant.timezone)).date()

    members = db.execute(
        select(TenantMembership.user_id, TenantMembership.role).where(
            TenantMembership.tenant_id == tenant.id, TenantMembership.status == "active"
        )
    ).all()
    active_users = {uid for uid, _ in members}
    admins = [uid for uid, role in members if role == "admin"]
    prefs = {
        p.user_id: p
        for p in db.scalars(select(NotificationPreference).where(NotificationPreference.tenant_id == tenant.id))
    }
    email_at = next_send_time(now, tenant.timezone, st.send_window_start or time(7), st.send_window_end or time(19))

    obligations = (
        db.scalars(
            select(Obligation).where(
                Obligation.tenant_id == tenant.id, Obligation.lifecycle == "activa", Obligation.deleted_at.is_(None)
            )
        )
        .unique()
        .all()
    )

    changes = queued = 0
    for o in obligations:
        new_status = compute_status(o.due_date, today, o.lifecycle, t)
        if new_status != o.status:
            db.add(
                ObligationStatusHistory(
                    tenant_id=tenant.id,
                    obligation_id=o.id,
                    from_status=o.status,
                    to_status=new_status,
                    from_lifecycle=o.lifecycle,
                    to_lifecycle=o.lifecycle,
                    reason="Motor diario",
                )
            )
            o.status = new_status
            changes += 1

        days = days_remaining(o.due_date, today)
        m = milestone(days, list(o.alert_offsets or offsets), overdue_every)
        if m is None:
            continue

        recipients: list[tuple[uuid.UUID, bool]] = []
        if o.owner_id in active_users:
            recipients.append((o.owner_id, False))
        else:
            recipients.extend((a, False) for a in admins)  # sin responsable: avisa a los administradores
        # Escalamiento al suplente desde el umbral crítico
        if days <= t.critical and o.backup_owner_id in active_users and o.backup_owner_id != o.owner_id:
            recipients.append((o.backup_owner_id, True))

        for uid, escalated in recipients:
            pref = prefs.get(uid)
            channels = []
            # Organización de demostración: nunca se envían correos reales, solo avisos internos
            if not tenant.is_demo and (pref is None or pref.email_enabled):
                channels.append(("email", email_at))
            if pref is None or pref.in_app_enabled:
                channels.append(("in_app", now))
            for channel, when in channels:
                # La notificación interna queda disponible de inmediato; el correo pasa por la cola
                in_app = channel == "in_app"
                qid = uuid.uuid4()
                stmt = (
                    insert(NotificationQueue)
                    .values(
                        id=qid,
                        tenant_id=tenant.id,
                        obligation_id=o.id,
                        recipient_id=uid,
                        channel=channel,
                        kind=kind_for(m),
                        offset_days=m,
                        due_date=o.due_date,
                        escalated=escalated,
                        idempotency_key=idempotency_key(o, m, channel, uid),
                        status="sent" if in_app else "pending",
                        attempts=1 if in_app else 0,
                        scheduled_for=when,
                        sent_at=now if in_app else None,
                        payload={"days_remaining": days, "status": new_status, "name": o.name},
                        created_at=now,
                        updated_at=now,
                    )
                    .on_conflict_do_nothing(index_elements=["idempotency_key"])
                    .returning(NotificationQueue.id)
                )
                inserted = 1 if db.execute(stmt).scalar() is not None else 0
                queued += inserted
                if inserted and in_app:
                    db.add(NotificationLog(tenant_id=tenant.id, queue_id=qid, attempt=1, result="sent"))
    db.commit()
    return changes, queued


def run_engine(session_factory: Callable[[], Session] = SessionLocal, now: datetime | None = None) -> EngineResult:
    now = now or datetime.now(UTC)
    result = EngineResult()
    with session_factory() as db:
        tenants = [(t.id, t.timezone) for t in _active_tenants(db)]
    for tenant_id, _ in tenants:
        try:
            with session_factory() as db:
                tenant = db.get(Tenant, tenant_id)
                changes, queued = process_tenant(db, tenant, now)
                result.status_changes += changes
                result.queued += queued
                result.tenants += 1
        except Exception as exc:  # un tenant con error no detiene a los demás
            logger.exception("Error en el motor", extra={"extra_fields": {"tenant_id": str(tenant_id)}})
            result.errors.append(f"{tenant_id}: {type(exc).__name__}")
    _save_run(session_factory, "expiry_engine.last_run", now, result)
    return result


def _save_run(session_factory, key: str, now: datetime, result: EngineResult) -> None:
    with session_factory() as db:
        value = {
            "at": now.isoformat(),
            "tenants": result.tenants,
            "status_changes": result.status_changes,
            "queued": result.queued,
            "errors": len(result.errors),
        }
        stmt = insert(SystemSetting).values(key=key, value=value, updated_at=now)
        db.execute(stmt.on_conflict_do_update(index_elements=["key"], set_={"value": value, "updated_at": now}))
        db.commit()


# --------------------------------------------------------------------------- entrega


def render_email(tenant: Tenant, o: Obligation, item: NotificationQueue, days: int, status: str) -> OutgoingEmail:
    responsable = o.department.name if o.department else (o.owner.full_name if o.owner else "Sin responsable asignado")
    due = o.due_date.strftime("%d/%m/%Y")
    if days > 0:
        headline = f"Vence en {days} día{'s' if days != 1 else ''}"
    elif days == 0:
        headline = "Vence hoy"
    else:
        headline = f"Venció hace {-days} día{'s' if days != -1 else ''}"
    url = f"{get_settings().frontend_url}/app/obligaciones/{o.id}"
    prefix = "[Escalamiento] " if item.escalated else ""
    subject = f"{prefix}Vence360: {o.name} · {headline}"
    lines = [
        ("Empresa", tenant.name),
        ("Obligación", o.name),
        ("Fecha de vencimiento", due),
        ("Días restantes", str(days)),
        ("Responsable", responsable),
        ("Estado", STATUS_LABELS.get(status, status)),
    ]
    text = "Vence360 — Alerta de vencimiento\n\n" + "\n".join(f"{k}: {v}" for k, v in lines)
    if item.escalated:
        text += "\n\nRecibes este aviso como responsable suplente."
    text += f"\n\nConsulta la plataforma para gestionar la renovación:\n{url}\n"
    rows = "".join(
        f'<tr><td style="padding:4px 12px 4px 0;color:#6b7280">{escape(k)}</td><td style="padding:4px 0"><strong>{escape(v)}</strong></td></tr>'
        for k, v in lines
    )
    html = (
        '<!doctype html><html lang="es"><body style="font-family:Inter,Arial,sans-serif;background:#f5f7fb;padding:24px">'
        '<div style="max-width:560px;margin:auto;background:#fff;border-radius:10px;padding:28px;border:1px solid #e5e7eb">'
        '<p style="color:#0b2545;font-weight:700;font-size:18px;margin:0 0 12px">Vence360 — Alerta de vencimiento</p>'
        f'<p style="font-size:16px;margin:0 0 16px">{escape(headline)}</p><table>{rows}</table>'
        + ("<p>Recibes este aviso como responsable suplente.</p>" if item.escalated else "")
        + f'<p><a href="{escape(url)}" style="background:#1d4ed8;color:#fff;padding:10px 18px;border-radius:8px;'
        'text-decoration:none;display:inline-block">Gestionar la renovación</a></p>'
        '<p style="color:#6b7280;font-size:12px">Puedes cambiar tus preferencias de aviso en Vence360.</p></div></body></html>'
    )
    return OutgoingEmail([], subject, text, html, {"kind": "obligation_alert", "queue_id": str(item.id)})


def _log(db: Session, item: NotificationQueue, result: str, detail: str | None = None) -> None:
    db.add(
        NotificationLog(tenant_id=item.tenant_id, queue_id=item.id, attempt=item.attempts, result=result, detail=detail)
    )


def deliver_tenant(
    db: Session, tenant: Tenant, now: datetime, sender: Callable[[OutgoingEmail], bool], limit: int = 200
) -> dict[str, int]:
    set_tenant_context(db, tenant.id)
    st = db.get(TenantSettings, tenant.id) or TenantSettings(tenant_id=tenant.id)
    today = now.astimezone(ZoneInfo(tenant.timezone)).date()
    counts = {"sent": 0, "failed": 0, "deferred": 0, "skipped": 0}
    items = db.scalars(
        select(NotificationQueue)
        .where(
            NotificationQueue.tenant_id == tenant.id,
            NotificationQueue.status == "pending",
            NotificationQueue.scheduled_for <= now,
        )
        .order_by(NotificationQueue.scheduled_for)
        .limit(limit)
        .with_for_update(skip_locked=True)
    ).all()
    for item in items:
        o = db.scalar(select(Obligation).where(Obligation.id == item.obligation_id))
        # La obligación cambió (renovada, archivada o eliminada): el aviso ya no aplica
        if o is None or o.lifecycle != "activa" or o.deleted_at is not None or o.due_date != item.due_date:
            item.status = "skipped"
            _log(db, item, "skipped", "La obligación cambió antes del envío")
            counts["skipped"] += 1
            continue
        days = days_remaining(o.due_date, today)
        if item.channel == "in_app":
            item.status, item.sent_at = "sent", now
            item.payload = {**(item.payload or {}), "days_remaining": days, "status": o.status, "name": o.name}
            _log(db, item, "sent")
            counts["sent"] += 1
            continue
        if tenant.is_demo:
            item.status = "skipped"
            _log(db, item, "skipped", "Organización de demostración: no se envían correos")
            counts["skipped"] += 1
            continue

        window_at = next_send_time(
            now, tenant.timezone, st.send_window_start or time(7), st.send_window_end or time(19)
        )
        if window_at > now:
            item.scheduled_for = window_at
            _log(db, item, "deferred", "Fuera del horario permitido")
            counts["deferred"] += 1
            continue

        user = db.get(User, item.recipient_id)
        if user is None or not user.is_active:
            item.status = "skipped"
            _log(db, item, "skipped", "Destinatario inactivo")
            counts["skipped"] += 1
            continue
        msg = render_email(tenant, o, item, days, o.status)
        msg.to = [user.email]
        item.attempts += 1
        ok = False
        error = None
        try:
            ok = sender(msg)
        except Exception as exc:  # el adaptador no debería lanzar, pero no se pierde el registro
            error = type(exc).__name__
        if ok:
            item.status, item.sent_at, item.last_error = "sent", now, None
            _log(db, item, "sent")
            counts["sent"] += 1
        else:
            item.last_error = error or "El proveedor de correo rechazó o no respondió"
            if item.attempts >= MAX_ATTEMPTS:
                item.status = "failed"
                counts["failed"] += 1
            else:
                item.scheduled_for = now + timedelta(minutes=2**item.attempts)
            _log(db, item, "error", item.last_error)
    db.commit()
    return counts


def dispatch(
    session_factory: Callable[[], Session] = SessionLocal,
    now: datetime | None = None,
    sender: Callable[[OutgoingEmail], bool] = send_email,
) -> dict[str, int]:
    now = now or datetime.now(UTC)
    totals = {"sent": 0, "failed": 0, "deferred": 0, "skipped": 0}
    with session_factory() as db:
        tenant_ids = [t.id for t in _active_tenants(db)]
    for tid in tenant_ids:
        try:
            with session_factory() as db:
                counts = deliver_tenant(db, db.get(Tenant, tid), now, sender)
            for k, v in counts.items():
                totals[k] += v
        except Exception:
            logger.exception("Error entregando notificaciones", extra={"extra_fields": {"tenant_id": str(tid)}})
    return totals


def today_for(tenant: Tenant, now: datetime | None = None) -> date:
    return (now or datetime.now(UTC)).astimezone(ZoneInfo(tenant.timezone)).date()
