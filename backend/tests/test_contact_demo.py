"""Etapa 7: formulario de contacto/demo y organización de demostración."""

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from conftest import auth, register
from sqlalchemy import text

from app.cli import seed_demo
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.services import notification_engine as ne

BOG = ZoneInfo("America/Bogota")
NOON = datetime.combine(datetime.now(BOG).date(), time(12), BOG).astimezone(UTC)
PW = "DemoSegura2026"


def _contact(**kw):
    data = {
        "kind": "demo",
        "name": "Marta Prueba",
        "company": "Ferretería Ficticia SAS",
        "email": "marta@ferreteriaficticia.co",
        "phone": "+57 310 000 0000",
        "sector": "Pyme",
        "company_size": "11-50",
        "message": "Queremos ver el calendario de vencimientos.",
        "accept_privacy": True,
    }
    data.update(kw)
    return data


def _superadmin(client, owner_engine):
    tokens = register(client, email="root@vence360ficticio.co", company_name="Plataforma SAS")
    with owner_engine.begin() as conn:
        conn.execute(text("UPDATE users SET is_superadmin = true WHERE email = 'root@vence360ficticio.co'"))
    return tokens


# --------------------------------------------------------------------------- contacto


def test_contact_request_is_stored_and_acknowledged(client, owner_engine, outbox, monkeypatch):
    monkeypatch.setattr(get_settings(), "sales_email", "ventas@vence360ficticio.co")
    r = client.post("/api/v1/public/contact", json=_contact(), headers={"User-Agent": "pytest"})
    assert r.status_code == 201, r.text
    with owner_engine.connect() as conn:
        row = conn.execute(text("SELECT * FROM contact_requests")).mappings().one()
        audit = conn.execute(text("SELECT action, tenant_id FROM audit_logs")).all()
    assert row["status"] == "nuevo" and row["privacy_version"] == "2026-12" and row["accept_privacy"]
    assert row["email"] == "marta@ferreteriaficticia.co" and row["user_agent"] == "pytest"
    assert ("contact.request_created", None) in audit
    kinds = {m.tags["kind"]: m for m in outbox}
    assert kinds["contact_ack"].to == ["marta@ferreteriaficticia.co"]
    assert kinds["contact_sales"].to == ["ventas@vence360ficticio.co"]
    assert "Ferretería Ficticia SAS" in kinds["contact_sales"].text


def test_contact_without_sales_email_only_acknowledges(client, outbox):
    assert client.post("/api/v1/public/contact", json=_contact(kind="contacto")).status_code == 201
    assert [m.tags["kind"] for m in outbox] == ["contact_ack"]


def test_contact_requires_consent_and_valid_data(client, owner_engine):
    assert client.post("/api/v1/public/contact", json=_contact(accept_privacy=False)).status_code == 422
    assert client.post("/api/v1/public/contact", json=_contact(email="no-es-correo")).status_code == 422
    assert client.post("/api/v1/public/contact", json=_contact(company_size="mil")).status_code == 422
    assert client.post("/api/v1/public/contact", json=_contact(phone="abc")).status_code == 422
    with owner_engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM contact_requests")).scalar() == 0


def test_contact_honeypot_is_silently_dropped(client, owner_engine, outbox):
    r = client.post("/api/v1/public/contact", json=_contact(website="http://spam.example"))
    assert r.status_code == 201
    with owner_engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM contact_requests")).scalar() == 0
    assert outbox == []


def test_contact_is_rate_limited(client):
    codes = [
        client.post("/api/v1/public/contact", json=_contact(email=f"p{i}@ferreteriaficticia.co")).status_code
        for i in range(6)
    ]
    assert codes == [201] * 5 + [429]


def test_contact_requests_admin_only(client, owner_engine):
    client.post("/api/v1/public/contact", json=_contact())
    normal = register(client)
    assert client.get("/api/v1/admin/contact-requests", headers=auth(normal)).status_code == 403
    root = _superadmin(client, owner_engine)
    page = client.get("/api/v1/admin/contact-requests", headers=auth(root)).json()
    assert page["total"] == 1 and page["new_count"] == 1
    rid = page["items"][0]["id"]
    assert "ip" not in page["items"][0]

    assert (
        client.patch(f"/api/v1/admin/contact-requests/{rid}", json={"status": "x"}, headers=auth(root)).status_code
        == 422
    )
    r = client.patch(f"/api/v1/admin/contact-requests/{rid}", json={"status": "contactado"}, headers=auth(root))
    assert r.status_code == 200 and r.json()["status"] == "contactado"
    page = client.get("/api/v1/admin/contact-requests?status=nuevo", headers=auth(root)).json()
    assert page["total"] == 0 and page["new_count"] == 0
    with owner_engine.connect() as conn:
        actions = conn.execute(text("SELECT action FROM audit_logs WHERE action LIKE 'contact.%'")).scalars().all()
    assert sorted(actions) == ["contact.request_created", "contact.status_changed"]


def test_app_role_cannot_delete_contact_requests(client, owner_engine):
    client.post("/api/v1/public/contact", json=_contact())
    with SessionLocal() as db:
        try:
            db.execute(text("DELETE FROM contact_requests"))
            db.commit()
            deleted = True
        except Exception:
            db.rollback()
            deleted = False
    assert deleted is False


# --------------------------------------------------------------------------- demo


def _seed(now=None):
    with SessionLocal() as db:
        return seed_demo.seed(db, PW, now=now)


def _login(client, local):
    r = client.post("/api/v1/auth/login", json={"email": f"{local}@{seed_demo.DEMO_DOMAIN}", "password": PW})
    assert r.status_code == 200, r.text
    return r.json()


def test_seed_demo_creates_fictitious_tenant_idempotently(client, owner_engine):
    res = _seed()
    assert res["created"] and res["obligations"] == 50 and res["renewals"] == 8
    again = _seed()
    assert again["created"] is False and again["obligations"] == 50

    admin = _login(client, "admin")
    me = client.get("/api/v1/auth/me", headers=auth(admin)).json()
    assert me["memberships"][0]["tenant_name"] == "Empresa Demo SAS"
    assert me["memberships"][0]["is_demo"] is True
    obligations = client.get("/api/v1/obligations?page_size=100", headers=auth(admin)).json()
    assert obligations["total"] == 50
    statuses = {o["status"] for o in obligations["items"]}
    assert {"vencido", "critico", "alerta", "proximo", "vigente"} <= statuses
    # cada rol entra con sus permisos
    for local, role in [("gestion", "gestor"), ("consulta", "consulta"), ("auditoria", "auditor")]:
        tokens = _login(client, local)
        assert client.get("/api/v1/auth/me", headers=auth(tokens)).json()["memberships"][0]["role"] == role
    with owner_engine.connect() as conn:
        emails = conn.execute(text("SELECT email FROM users")).scalars().all()
        queued_email = conn.execute(text("SELECT count(*) FROM notification_queue WHERE channel = 'email'")).scalar()
        in_app = conn.execute(text("SELECT count(*) FROM notification_queue WHERE channel = 'in_app'")).scalar()
    assert all(e.endswith("@empresademo.example") for e in emails)
    assert queued_email == 0 and in_app > 0


def test_demo_tenant_never_sends_email(client, owner_engine, outbox):
    _seed()
    ne.run_engine(now=NOON + timedelta(days=1))
    # aunque alguien marque una fila de correo como pendiente, el despacho la omite
    with owner_engine.begin() as conn:
        tid = conn.execute(text("SELECT id FROM tenants WHERE slug = 'empresa-demo'")).scalar()
        oid = conn.execute(text("SELECT id FROM obligations WHERE tenant_id = :t LIMIT 1"), {"t": tid}).scalar()
        uid = conn.execute(text("SELECT id FROM users LIMIT 1")).scalar()
        conn.execute(
            text(
                "INSERT INTO notification_queue (id, tenant_id, obligation_id, recipient_id, channel, kind, offset_days,"
                " due_date, escalated, idempotency_key, status, attempts, scheduled_for, payload, created_at, updated_at) "
                "SELECT gen_random_uuid(), :t, :o, :u, 'email', 'anticipada', 7, due_date, false, 'forzada', 'pending',"
                " 0, now() - interval '1 hour', '{}'::jsonb, now(), now() FROM obligations WHERE id = :o"
            ),
            {"t": tid, "o": oid, "u": uid},
        )
    outbox.clear()
    ne.dispatch()
    assert outbox == []
    with owner_engine.connect() as conn:
        status = conn.execute(text("SELECT status FROM notification_queue WHERE idempotency_key = 'forzada'")).scalar()
        pending = conn.execute(
            text("SELECT count(*) FROM notification_queue WHERE channel = 'email' AND status = 'pending'")
        ).scalar()
    assert status == "skipped" and pending == 0


def test_demo_tenant_blocks_invites_and_password_reset_mail(client, outbox):
    _seed()
    admin = _login(client, "admin")
    r = client.post(
        "/api/v1/users/invite",
        json={"email": "nuevo@empresademo.example", "full_name": "Persona Nueva", "role": "consulta"},
        headers=auth(admin),
    )
    assert r.status_code == 403 and r.json()["error"]["code"] == "demo_tenant"
    outbox.clear()
    assert client.post("/api/v1/auth/forgot-password", json={"email": "admin@empresademo.example"}).status_code == 200
    assert outbox == []


def test_demo_tenant_is_isolated_from_other_tenants(client):
    _seed()
    other = register(client)
    assert client.get("/api/v1/obligations", headers=auth(other)).json()["total"] == 0


def test_seed_reset_recreates_only_demo(client, owner_engine):
    other = register(client)
    _seed()
    with SessionLocal() as db:
        assert seed_demo.reset_demo(db) is True
    with owner_engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM tenants WHERE slug = 'empresa-demo'")).scalar() == 0
        assert conn.execute(text("SELECT count(*) FROM users WHERE email LIKE '%empresademo.example'")).scalar() == 0
    assert client.get("/api/v1/auth/me", headers=auth(other)).status_code == 200
    assert _seed()["created"] is True


def test_seed_password_policy(monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", "corta")
    try:
        seed_demo.demo_password()
        raise AssertionError("debió rechazar la contraseña")
    except SystemExit as exc:
        assert "política" in str(exc)
    monkeypatch.delenv("DEMO_PASSWORD")
    pw, generated = seed_demo.demo_password()
    assert generated and len(pw) >= 10
