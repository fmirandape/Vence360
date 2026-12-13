"""Criterio crítico: una organización nunca accede a datos de otra."""

import uuid

from conftest import auth, register
from sqlalchemy import text

from app.core.db import SessionLocal, set_tenant_context


def _two_tenants(client):
    a = register(client)
    b = register(client, company_name="Empresa Dos SAS", email="beto@empresados.co", admin_name="Beto Dos")
    ta = client.get("/api/v1/tenants/current", headers=auth(a)).json()
    tb = client.get("/api/v1/tenants/current", headers=auth(b)).json()
    return a, b, ta, tb


def test_cannot_select_other_tenant_with_header(client):
    a, _, ta, tb = _two_tenants(client)
    r = client.get("/api/v1/tenants/current", headers={**auth(a), "X-Tenant-ID": tb["id"]})
    assert r.status_code == 404
    r = client.get("/api/v1/users", headers={**auth(a), "X-Tenant-ID": tb["id"]})
    assert r.status_code == 404
    r = client.get("/api/v1/tenants/current", headers={**auth(a), "X-Tenant-ID": ta["id"]})
    assert r.status_code == 200


def test_user_list_only_shows_own_tenant(client):
    a, b, _, _ = _two_tenants(client)
    emails_a = {u["email"] for u in client.get("/api/v1/users", headers=auth(a)).json()}
    emails_b = {u["email"] for u in client.get("/api/v1/users", headers=auth(b)).json()}
    assert emails_a == {"ana@empresauno.co"}
    assert emails_b == {"beto@empresados.co"}


def test_cannot_modify_other_tenant_membership(client):
    a, b, _, _ = _two_tenants(client)
    member_b = client.get("/api/v1/users", headers=auth(b)).json()[0]["membership_id"]
    r = client.patch(f"/api/v1/users/{member_b}", json={"role": "consulta"}, headers=auth(a))
    assert r.status_code == 404


def test_audit_only_shows_own_tenant(client):
    a, _, ta, _ = _two_tenants(client)
    items = client.get("/api/v1/audit", headers=auth(a)).json()["items"]
    assert items and all(i["tenant_id"] == ta["id"] for i in items)


def test_rls_blocks_queries_without_filter(client):
    """Aunque el código olvide filtrar por tenant, PostgreSQL solo devuelve filas del tenant activo."""
    _, _, ta, tb = _two_tenants(client)
    with SessionLocal() as db:
        # Sin contexto de tenant: cero filas
        assert db.execute(text("SELECT count(*) FROM subscriptions")).scalar() == 0
        assert db.execute(text("SELECT count(*) FROM audit_logs")).scalar() == 0
        set_tenant_context(db, ta["id"])
        rows = db.execute(text("SELECT DISTINCT tenant_id::text FROM subscriptions")).scalars().all()
        assert rows == [ta["id"]]
        rows = db.execute(text("SELECT DISTINCT tenant_id::text FROM tenant_memberships")).scalars().all()
        assert rows == [ta["id"]]


def test_rls_blocks_cross_tenant_writes(client):
    _, _, ta, tb = _two_tenants(client)
    with SessionLocal() as db:
        set_tenant_context(db, ta["id"])
        updated = db.execute(
            text("UPDATE tenant_settings SET threshold_upcoming_days = 99 WHERE tenant_id = :t"), {"t": tb["id"]}
        ).rowcount
        assert updated == 0
        try:
            db.execute(
                text("INSERT INTO audit_logs (id, tenant_id, action, result) VALUES (:id, :t, 'x', 'success')"),
                {"id": uuid.uuid4(), "t": tb["id"]},
            )
            raise AssertionError("RLS debió bloquear la inserción en otro tenant")
        except Exception as exc:  # noqa: BLE001
            assert "row-level security" in str(exc)
        db.rollback()


def test_audit_log_is_append_only(client):
    _two_tenants(client)
    with SessionLocal() as db:
        try:
            db.execute(text("DELETE FROM audit_logs"))
            raise AssertionError("El rol de aplicación no debe poder borrar auditoría")
        except Exception as exc:  # noqa: BLE001
            assert "permission denied" in str(exc)
        db.rollback()
