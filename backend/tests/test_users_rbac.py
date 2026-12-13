from conftest import auth, register, token_from_outbox

from app.security.rbac import Perm, Role, has_permission


def test_rbac_matrix():
    assert has_permission(Role.ADMIN, Perm.USERS_MANAGE)
    assert has_permission(Role.GESTOR, Perm.OBLIGATIONS_WRITE)
    assert not has_permission(Role.GESTOR, Perm.USERS_MANAGE)
    assert not has_permission(Role.CONSULTA, Perm.OBLIGATIONS_WRITE)
    assert has_permission(Role.AUDITOR, Perm.AUDIT_READ)
    assert not has_permission(Role.AUDITOR, Perm.OBLIGATIONS_WRITE)
    assert not has_permission(Role.AUDITOR, Perm.RENEWALS_WRITE)
    assert not has_permission("desconocido", Perm.TENANT_READ)


def _upgrade_plan(owner_engine, code="basico"):
    from sqlalchemy import text

    with owner_engine.begin() as conn:
        conn.execute(text("UPDATE subscriptions SET plan_id = (SELECT id FROM plans WHERE code = :c)"), {"c": code})


def _invite_and_accept(client, admin_tokens, email, role):
    r = client.post(
        "/api/v1/users/invite",
        json={"email": email, "full_name": "Persona Invitada", "role": role},
        headers=auth(admin_tokens),
    )
    assert r.status_code == 201, r.text
    token = token_from_outbox("invite")
    r = client.post("/api/v1/auth/accept-invite", json={"token": token, "password": "ClaveInvitada123"})
    assert r.status_code == 200, r.text
    return r.json()


def test_free_plan_limits_users(client):
    tokens = register(client)
    r = client.post(
        "/api/v1/users/invite",
        json={"email": "otro@empresauno.co", "full_name": "Otro", "role": "gestor"},
        headers=auth(tokens),
    )
    assert r.status_code == 402
    assert r.json()["error"]["code"] == "plan_limit_reached"


def test_invite_accept_and_roles(client, owner_engine):
    admin = register(client)
    _upgrade_plan(owner_engine)
    gestor = _invite_and_accept(client, admin, "gestor@empresauno.co", "gestor")
    me = client.get("/api/v1/auth/me", headers=auth(gestor)).json()
    assert me["memberships"][0]["role"] == "gestor"
    assert me["email_verified"] is True

    # El gestor ve usuarios pero no puede invitar ni cambiar configuración
    assert client.get("/api/v1/users", headers=auth(gestor)).status_code == 200
    r = client.post(
        "/api/v1/users/invite",
        json={"email": "x@empresauno.co", "full_name": "X", "role": "admin"},
        headers=auth(gestor),
    )
    assert r.status_code == 403
    assert client.patch("/api/v1/tenants/current", json={"name": "Hack"}, headers=auth(gestor)).status_code == 403

    # Seat limit del plan Básico (3 usuarios)
    _invite_and_accept(client, admin, "auditor@empresauno.co", "auditor")
    r = client.post(
        "/api/v1/users/invite",
        json={"email": "cuarto@empresauno.co", "full_name": "Cuarto", "role": "consulta"},
        headers=auth(admin),
    )
    assert r.status_code == 402


def test_auditor_reads_audit_but_cannot_modify(client, owner_engine):
    admin = register(client)
    _upgrade_plan(owner_engine)
    auditor = _invite_and_accept(client, admin, "auditor@empresauno.co", "auditor")
    assert client.get("/api/v1/audit", headers=auth(auditor)).status_code == 200
    assert (
        client.patch(
            "/api/v1/tenants/current/settings", json={"threshold_upcoming_days": 40}, headers=auth(auditor)
        ).status_code
        == 403
    )


def test_consulta_cannot_read_audit(client, owner_engine):
    admin = register(client)
    _upgrade_plan(owner_engine)
    consulta = _invite_and_accept(client, admin, "consulta@empresauno.co", "consulta")
    assert client.get("/api/v1/audit", headers=auth(consulta)).status_code == 403
    assert client.get("/api/v1/tenants/current", headers=auth(consulta)).status_code == 200


def test_cannot_remove_last_admin_or_self(client, owner_engine):
    admin = register(client)
    _upgrade_plan(owner_engine)
    users = client.get("/api/v1/users", headers=auth(admin)).json()
    own = users[0]["membership_id"]
    r = client.patch(f"/api/v1/users/{own}", json={"role": "gestor"}, headers=auth(admin))
    assert r.status_code == 403


def test_disable_user_blocks_access(client, owner_engine):
    admin = register(client)
    _upgrade_plan(owner_engine)
    gestor = _invite_and_accept(client, admin, "gestor@empresauno.co", "gestor")
    member = next(
        u for u in client.get("/api/v1/users", headers=auth(admin)).json() if u["email"] == "gestor@empresauno.co"
    )
    r = client.patch(f"/api/v1/users/{member['membership_id']}", json={"status": "disabled"}, headers=auth(admin))
    assert r.status_code == 200
    assert client.get("/api/v1/tenants/current", headers=auth(gestor)).status_code == 404
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": gestor["refresh_token"]}).status_code == 401


def test_settings_validation_and_audit(client):
    admin = register(client)
    r = client.patch("/api/v1/tenants/current/settings", json={"threshold_upcoming_days": 10}, headers=auth(admin))
    assert r.status_code == 400
    r = client.patch(
        "/api/v1/tenants/current/settings",
        json={"threshold_upcoming_days": 45, "alert_offsets": [7, 30, 30, 1]},
        headers=auth(admin),
    )
    assert r.status_code == 200
    assert r.json()["alert_offsets"] == [30, 7, 1]
    actions = [i["action"] for i in client.get("/api/v1/audit", headers=auth(admin)).json()["items"]]
    assert "tenant.settings_updated" in actions
