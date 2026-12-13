"""Motor de vencimientos y notificaciones con fecha y hora fijas (zona America/Bogota)."""

import uuid
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from conftest import auth, register, token_from_outbox
from sqlalchemy import text

from app.services import notification_engine as ne

BOG = ZoneInfo("America/Bogota")
BASE = datetime.now(BOG).date()
NOON = datetime.combine(BASE, time(12), BOG).astimezone(UTC)
OFFSETS = [90, 60, 30, 15, 7, 3, 1, 0]


# --------------------------------------------------------------------------- reglas puras


@pytest.mark.parametrize(
    ("days", "expected"),
    [
        (120, None),
        (90, 90),
        (75, 90),
        (30, 30),
        (8, 15),
        (7, 7),
        (2, 3),
        (1, 1),
        (0, 0),
        (-1, 0),
        (-6, 0),
        (-7, -7),
        (-13, -7),
        (-14, -14),
    ],
)
def test_milestone(days, expected):
    assert ne.milestone(days, OFFSETS, 7) == expected


def test_milestone_without_overdue_reminders():
    assert ne.milestone(-30, OFFSETS, 0) == 0
    assert ne.milestone(-30, [30, 7], 0) is None


def test_send_window():
    start, end = time(7), time(19)
    inside = datetime(2026, 3, 10, 10, 0, tzinfo=BOG)
    assert ne.next_send_time(inside, "America/Bogota", start, end) == inside
    early = datetime(2026, 3, 10, 5, 0, tzinfo=BOG)
    assert ne.next_send_time(early, "America/Bogota", start, end) == datetime(2026, 3, 10, 7, 0, tzinfo=BOG)
    late = datetime(2026, 3, 10, 21, 0, tzinfo=BOG)
    assert ne.next_send_time(late, "America/Bogota", start, end) == datetime(2026, 3, 11, 7, 0, tzinfo=BOG)


# --------------------------------------------------------------------------- utilidades


def _category(client, tokens):
    return next(
        c["id"] for c in client.get("/api/v1/categories", headers=auth(tokens)).json() if c["name"] == "Pólizas"
    )


def _obligation(client, tokens, days, name="Póliza todo riesgo", **kw):
    data = {
        "name": name,
        "category_id": _category(client, tokens),
        "due_date": (BASE + timedelta(days=days)).isoformat(),
    }
    data.update(kw)
    r = client.post("/api/v1/obligations", json=data, headers=auth(tokens))
    assert r.status_code == 201, r.text
    return r.json()


def _queue(owner_engine, **where):
    cond = " AND ".join(f"{k} = :{k}" for k in where) or "TRUE"
    with owner_engine.connect() as conn:
        return [dict(r._mapping) for r in conn.execute(text(f"SELECT * FROM notification_queue WHERE {cond}"), where)]


def _upgrade(owner_engine):
    with owner_engine.begin() as conn:
        conn.execute(text("UPDATE subscriptions SET plan_id = (SELECT id FROM plans WHERE code = 'profesional')"))


def _invite(client, admin, email, role):
    r = client.post(
        "/api/v1/users/invite", json={"email": email, "full_name": "Gina Gestora", "role": role}, headers=auth(admin)
    )
    assert r.status_code == 201, r.text
    r = client.post(
        "/api/v1/auth/accept-invite", json={"token": token_from_outbox("invite"), "password": "ClaveInvitada123"}
    )
    assert r.status_code == 200, r.text
    return r.json()


def _me(client, tokens):
    return client.get("/api/v1/auth/me", headers=auth(tokens)).json()["id"]


# --------------------------------------------------------------------------- motor


def test_engine_queues_once_and_dispatch_sends_email(client, owner_engine, outbox):
    admin = register(client)
    _obligation(client, admin, 7)
    _obligation(client, admin, 120, name="Lejana")  # sin hito todavía

    r = ne.run_engine(now=NOON)
    assert (r.tenants, r.queued, r.errors) == (1, 2, [])
    rows = _queue(owner_engine)
    assert {(q["channel"], q["status"], q["offset_days"], q["kind"]) for q in rows} == {
        ("email", "pending", 7, "anticipada"),
        ("in_app", "sent", 7, "anticipada"),
    }
    # Idempotente: otra ejecución el mismo día no duplica
    assert ne.run_engine(now=NOON + timedelta(hours=1)).queued == 0
    assert len(_queue(owner_engine)) == 2

    outbox.clear()
    assert ne.dispatch(now=NOON)["sent"] == 1
    assert len(outbox) == 1
    msg = outbox[0]
    assert msg.to == ["ana@empresauno.co"]
    assert msg.subject == "Vence360: Póliza todo riesgo · Vence en 7 días"
    assert "Empresa: Empresa Uno SAS" in msg.text and "Estado: Crítico" in msg.text
    assert "/app/obligaciones/" in msg.text
    assert ne.dispatch(now=NOON + timedelta(minutes=5))["sent"] == 0  # nada pendiente

    # Al día siguiente no hay nuevo hito (6 días cae en el aviso de 7 ya enviado)
    assert ne.run_engine(now=NOON + timedelta(days=1)).queued == 0
    # A los 3 días sí
    assert ne.run_engine(now=NOON + timedelta(days=4)).queued == 2

    with owner_engine.connect() as conn:
        last = conn.execute(text("SELECT value FROM system_settings WHERE key = 'expiry_engine.last_run'")).scalar()
    assert last["tenants"] == 1


def test_engine_recomputes_status_with_history(client, owner_engine):
    admin = register(client)
    o = _obligation(client, admin, 20)
    assert o["status"] == "proximo"
    r = ne.run_engine(now=NOON + timedelta(days=15))  # quedan 5 días
    assert r.status_changes == 1
    detail = client.get(f"/api/v1/obligations/{o['id']}", headers=auth(admin)).json()
    assert detail["status"] == "critico"
    hist = client.get(f"/api/v1/obligations/{o['id']}/history", headers=auth(admin)).json()
    assert any(h["reason"] == "Motor diario" and h["to_status"] == "critico" for h in hist)


def test_overdue_reminders(client, owner_engine):
    admin = register(client)
    _obligation(client, admin, -8)
    ne.run_engine(now=NOON)
    rows = _queue(owner_engine, channel="email")
    assert [(q["kind"], q["offset_days"]) for q in rows] == [("vencida", -7)]
    ne.dispatch(now=NOON)


def test_escalation_to_backup_owner(client, owner_engine, outbox):
    admin = register(client)
    _upgrade(owner_engine)
    gestor = _invite(client, admin, "gina@empresauno.co", "gestor")
    admin_id, gestor_id = _me(client, admin), _me(client, gestor)
    _obligation(client, admin, 30, owner_id=admin_id, backup_owner_id=gestor_id, name="Contrato arriendo")
    ne.run_engine(now=NOON)
    assert {q["recipient_id"] for q in _queue(owner_engine)} == {uuid.UUID(admin_id)}  # aún no crítico

    ne.run_engine(now=NOON + timedelta(days=27))  # quedan 3 días
    esc = [q for q in _queue(owner_engine, escalated=True)]
    assert {(q["channel"], str(q["recipient_id"])) for q in esc} == {("email", gestor_id), ("in_app", gestor_id)}
    outbox.clear()
    ne.dispatch(now=NOON + timedelta(days=27))
    subjects = {m.to[0]: m.subject for m in outbox}
    assert subjects["gina@empresauno.co"].startswith("[Escalamiento] Vence360: Contrato arriendo")
    assert not subjects["ana@empresauno.co"].startswith("[Escalamiento]")
    # El suplente ve la alerta en su bandeja
    inbox = client.get("/api/v1/notifications", headers=auth(gestor)).json()
    assert inbox["unread"] == 1 and inbox["items"][0]["escalated"] is True


def test_email_deferred_outside_window(client, owner_engine, outbox):
    admin = register(client)
    _obligation(client, admin, 15)
    night = datetime.combine(BASE, time(21), BOG).astimezone(UTC)
    ne.run_engine(now=night)
    email = _queue(owner_engine, channel="email")[0]
    assert email["scheduled_for"] == datetime.combine(BASE + timedelta(days=1), time(7), BOG)
    outbox.clear()
    assert ne.dispatch(now=night)["sent"] == 0
    assert ne.dispatch(now=email["scheduled_for"] + timedelta(minutes=1))["sent"] == 1
    assert len(outbox) == 1


def test_retries_then_failed(client, owner_engine):
    admin = register(client)
    _obligation(client, admin, 3)
    ne.run_engine(now=NOON)
    now = NOON
    for attempt in range(1, ne.MAX_ATTEMPTS + 1):
        ne.dispatch(now=now, sender=lambda m: False)
        q = _queue(owner_engine, channel="email")[0]
        assert q["attempts"] == attempt
        now = q["scheduled_for"] + timedelta(seconds=1)
    assert q["status"] == "failed" and q["last_error"]
    with owner_engine.connect() as conn:
        n = conn.execute(
            text("SELECT count(*) FROM notification_logs WHERE queue_id = :q AND result = 'error'"), {"q": q["id"]}
        ).scalar()
    assert n == ne.MAX_ATTEMPTS
    status = client.get("/api/v1/notifications/engine", headers=auth(admin)).json()
    assert status["failed_emails"] == 1


def test_changed_obligation_is_skipped(client, owner_engine, outbox):
    admin = register(client)
    o = _obligation(client, admin, 7)
    ne.run_engine(now=NOON)
    r = client.patch(
        f"/api/v1/obligations/{o['id']}",
        json={"due_date": (BASE + timedelta(days=200)).isoformat()},
        headers=auth(admin),
    )
    assert r.status_code == 200, r.text
    outbox.clear()
    assert ne.dispatch(now=NOON)["skipped"] == 1
    assert outbox == []


def test_preferences_disable_email(client, owner_engine):
    admin = register(client)
    r = client.put(
        "/api/v1/notifications/preferences", json={"email_enabled": False, "in_app_enabled": True}, headers=auth(admin)
    )
    assert r.status_code == 200 and r.json()["email_enabled"] is False
    assert client.get("/api/v1/notifications/preferences", headers=auth(admin)).json()["email_enabled"] is False
    _obligation(client, admin, 1)
    ne.run_engine(now=NOON)
    assert {q["channel"] for q in _queue(owner_engine)} == {"in_app"}


# --------------------------------------------------------------------------- API y aislamiento


def test_inbox_read_and_isolation(client, owner_engine):
    a = register(client)
    b = register(client, company_name="Empresa Dos SAS", tax_id="900999888-1", email="bruno@empresados.co")
    _obligation(client, a, 0, name="Impuesto predial")
    _obligation(client, b, 30, name="Dominio web")
    ne.run_engine(now=NOON)

    ia = client.get("/api/v1/notifications", headers=auth(a)).json()
    ib = client.get("/api/v1/notifications", headers=auth(b)).json()
    assert [i["obligation_name"] for i in ia["items"]] == ["Impuesto predial"]
    assert [i["obligation_name"] for i in ib["items"]] == ["Dominio web"]
    assert ia["items"][0]["kind"] == "vencimiento"

    # B no puede marcar como leída una notificación de A
    nid = ia["items"][0]["id"]
    assert client.post(f"/api/v1/notifications/{nid}/read", headers=auth(b)).status_code == 404
    assert client.post(f"/api/v1/notifications/{nid}/read", headers=auth(a)).json()["unread"] == 0
    assert client.get("/api/v1/notifications/unread-count", headers=auth(b)).json()["unread"] == 1
    assert client.post("/api/v1/notifications/read-all", headers=auth(b)).json()["unread"] == 0

    # El historial de envíos solo muestra la propia organización
    da = client.get("/api/v1/notifications/deliveries", headers=auth(a)).json()
    assert da["total"] == 2 and {d["obligation_name"] for d in da["items"]} == {"Impuesto predial"}
    assert client.get("/api/v1/notifications/deliveries?channel=email", headers=auth(b)).json()["total"] == 1


def test_rls_hides_other_tenant_queue(client, owner_engine):
    a = register(client)
    register(client, company_name="Empresa Dos SAS", tax_id="900999888-1", email="bruno@empresados.co")
    _obligation(client, a, 1)
    ne.run_engine(now=NOON)
    from app.core.db import SessionLocal, set_tenant_context

    with owner_engine.connect() as conn:
        tid_b = conn.execute(text("SELECT id FROM tenants WHERE name = 'Empresa Dos SAS'")).scalar()
    with SessionLocal() as db:
        assert db.execute(text("SELECT count(*) FROM notification_queue")).scalar() == 0  # sin contexto
        set_tenant_context(db, tid_b)
        assert db.execute(text("SELECT count(*) FROM notification_queue")).scalar() == 0
        assert db.execute(text("SELECT count(*) FROM notification_logs")).scalar() == 0


def test_admin_only_endpoints_and_run_now(client, owner_engine):
    admin = register(client)
    _upgrade(owner_engine)
    consulta = _invite(client, admin, "carlos@empresauno.co", "consulta")
    for path in ("/api/v1/notifications/deliveries", "/api/v1/notifications/engine"):
        assert client.get(path, headers=auth(consulta)).status_code == 403
    assert client.post("/api/v1/notifications/engine/run", headers=auth(consulta)).status_code == 403
    # La consulta sí tiene su propia bandeja y preferencias
    assert client.get("/api/v1/notifications", headers=auth(consulta)).status_code == 200

    _obligation(client, admin, 3)
    r = client.post("/api/v1/notifications/engine/run", headers=auth(admin))
    assert r.status_code == 200 and r.json()["queued"] == 2
    assert client.post("/api/v1/notifications/engine/run", headers=auth(admin)).json()["queued"] == 0
    logs = client.get("/api/v1/audit", headers=auth(admin)).json()
    assert any(e["action"] == "notifications.engine_run" for e in logs["items"])
