from conftest import auth, register, register_payload, token_from_outbox


def test_register_creates_tenant_admin_and_trial(client, outbox):
    tokens = register(client)
    me = client.get("/api/v1/auth/me", headers=auth(tokens)).json()
    assert me["email"] == "ana@empresauno.co"
    assert me["email_verified"] is False
    assert len(me["memberships"]) == 1
    assert me["memberships"][0]["role"] == "admin"
    assert "users:manage" in me["memberships"][0]["permissions"]

    sub = client.get("/api/v1/tenants/current/subscription", headers=auth(tokens)).json()
    assert sub["status"] == "trialing"
    assert sub["plan"]["code"] == "free"
    assert sub["trial_ends_at"]

    tenant = client.get("/api/v1/tenants/current", headers=auth(tokens)).json()
    assert tenant["timezone"] == "America/Bogota"
    assert tenant["currency"] == "COP"
    assert any(m.tags.get("kind") == "verify_email" for m in outbox)


def test_register_requires_consent(client):
    r = client.post("/api/v1/auth/register", json=register_payload(accept_privacy=False))
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "consent_required"


def test_register_rejects_weak_password(client):
    r = client.post("/api/v1/auth/register", json=register_payload(password="corta"))
    assert r.status_code == 422


def test_register_duplicate_email_case_insensitive(client):
    register(client)
    r = client.post("/api/v1/auth/register", json=register_payload(email="ANA@empresauno.co", company_name="Otra"))
    assert r.status_code == 409


def test_login_and_refresh_rotation(client):
    register(client)
    r = client.post("/api/v1/auth/login", json={"email": "ana@empresauno.co", "password": "ClaveSegura123"})
    assert r.status_code == 200
    tokens = r.json()
    r2 = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r2.status_code == 200
    new = r2.json()
    assert new["refresh_token"] != tokens["refresh_token"]
    # Reutilizar el refresh anterior se detecta y revoca todas las sesiones
    r3 = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r3.status_code == 401
    r4 = client.post("/api/v1/auth/refresh", json={"refresh_token": new["refresh_token"]})
    assert r4.status_code == 401


def test_login_wrong_password_and_lockout(client):
    register(client)
    for _ in range(5):
        r = client.post("/api/v1/auth/login", json={"email": "ana@empresauno.co", "password": "Incorrecta999"})
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "invalid_credentials"
    r = client.post("/api/v1/auth/login", json={"email": "ana@empresauno.co", "password": "ClaveSegura123"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "account_locked"


def test_login_unknown_email_same_message(client):
    r = client.post("/api/v1/auth/login", json={"email": "nadie@desconocido.co", "password": "ClaveSegura123"})
    assert r.status_code == 401
    assert r.json()["error"]["message"] == "Correo o contraseña incorrectos"


def test_logout_revokes_refresh(client):
    tokens = register(client)
    r = client.post("/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]}, headers=auth(tokens))
    assert r.status_code == 200
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401


def test_verify_email(client):
    tokens = register(client)
    token = token_from_outbox("verify_email")
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    assert client.get("/api/v1/auth/me", headers=auth(tokens)).json()["email_verified"] is True
    # Un solo uso
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 401


def test_password_recovery(client):
    old = register(client)
    r = client.post("/api/v1/auth/forgot-password", json={"email": "ana@empresauno.co"})
    assert r.status_code == 200
    token = token_from_outbox("reset_password")
    r = client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "NuevaClave456"})
    assert r.status_code == 200
    # El refresh anterior queda revocado
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": old["refresh_token"]}).status_code == 401
    assert (
        client.post("/api/v1/auth/login", json={"email": "ana@empresauno.co", "password": "ClaveSegura123"}).status_code
        == 401
    )
    assert (
        client.post("/api/v1/auth/login", json={"email": "ana@empresauno.co", "password": "NuevaClave456"}).status_code
        == 200
    )
    # Token de un solo uso
    r = client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "OtraClave789"})
    assert r.status_code == 401


def test_forgot_password_unknown_email_does_not_reveal(client, outbox):
    r = client.post("/api/v1/auth/forgot-password", json={"email": "nadie@desconocido.co"})
    assert r.status_code == 200
    assert outbox == []


def test_invalid_and_missing_token(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    r = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer abc.def.ghi"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "invalid_token"


def test_audit_records_login_without_secrets(client):
    tokens = register(client)
    client.post("/api/v1/auth/login", json={"email": "ana@empresauno.co", "password": "Incorrecta999"})
    client.post("/api/v1/auth/login", json={"email": "ana@empresauno.co", "password": "ClaveSegura123"})
    items = client.get("/api/v1/audit", headers=auth(tokens)).json()["items"]
    actions = [i["action"] for i in items]
    assert "tenant.registered" in actions
    assert "auth.login" in actions
    assert "auth.login_failed" in actions
    assert "ClaveSegura123" not in str(items)
    assert all(i["correlation_id"] for i in items)


def test_auth_rate_limit(client):
    codes = [
        client.post("/api/v1/auth/forgot-password", json={"email": f"x{i}@desconocido.co"}).status_code
        for i in range(25)
    ]
    assert 429 in codes


def test_refresh_has_its_own_higher_limit(client):
    """Recargar la página usa el refresh: 30 seguidos desde una IP no deben cerrar la sesión."""
    tokens = register(client)
    for _ in range(30):
        r = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
        assert r.status_code == 200, r.text
        tokens = r.json()
    codes = [client.post("/api/v1/auth/refresh", json={"refresh_token": "x" * 43}).status_code for _ in range(100)]
    assert 429 in codes  # sigue habiendo un tope
