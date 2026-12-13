from datetime import date, timedelta

from conftest import auth, register, token_from_outbox
from sqlalchemy import text


def _upgrade(owner_engine, code="profesional"):
    with owner_engine.begin() as conn:
        conn.execute(text("UPDATE subscriptions SET plan_id = (SELECT id FROM plans WHERE code = :c)"), {"c": code})


def _category(client, tokens, name="Pólizas"):
    cats = client.get("/api/v1/categories", headers=auth(tokens)).json()
    return next(c["id"] for c in cats if c["name"] == name)


def _payload(client, tokens, days=40, **kw):
    data = {
        "name": "Póliza todo riesgo",
        "category_id": _category(client, tokens),
        "due_date": (date.today() + timedelta(days=days)).isoformat(),
        "criticality": "alta",
        "estimated_value": "1500000",
        "tags": ["seguros", "sede"],
    }
    data.update(kw)
    return data


def _create(client, tokens, **kw):
    r = client.post("/api/v1/obligations", json=_payload(client, tokens, **kw), headers=auth(tokens))
    assert r.status_code == 201, r.text
    return r.json()


def test_registration_seeds_17_default_categories(client):
    tokens = register(client)
    cats = client.get("/api/v1/categories", headers=auth(tokens)).json()
    assert len(cats) == 17
    assert {"Contratos", "Certificados SSL", "Impuestos", "Otros"} <= {c["name"] for c in cats}


def test_create_and_status(client):
    tokens = register(client)
    o = _create(client, tokens, days=5)
    assert o["status"] == "critico"
    assert o["days_remaining"] == 5
    assert o["category"]["name"] == "Pólizas"
    assert o["lifecycle"] == "activa"
    assert _create(client, tokens, days=60, name="Otra")["status"] == "vigente"
    assert _create(client, tokens, days=-2, name="Vencida")["status"] == "vencido"


def test_free_plan_limits_active_obligations(client):
    tokens = register(client)
    for i in range(5):
        _create(client, tokens, name=f"Obligación {i}")
    r = client.post("/api/v1/obligations", json=_payload(client, tokens, name="Sexta"), headers=auth(tokens))
    assert r.status_code == 402
    # Archivar libera cupo
    first = client.get("/api/v1/obligations", headers=auth(tokens)).json()["items"][0]
    assert client.post(f"/api/v1/obligations/{first['id']}/archive", headers=auth(tokens)).status_code == 200
    assert (
        client.post(
            "/api/v1/obligations", json=_payload(client, tokens, name="Sexta"), headers=auth(tokens)
        ).status_code
        == 201
    )


def test_update_due_date_recomputes_status_and_records_history(client):
    tokens = register(client)
    o = _create(client, tokens, days=60)
    r = client.patch(
        f"/api/v1/obligations/{o['id']}",
        json={"due_date": (date.today() + timedelta(days=3)).isoformat()},
        headers=auth(tokens),
    )
    assert r.status_code == 200
    assert r.json()["status"] == "critico"
    hist = client.get(f"/api/v1/obligations/{o['id']}/history", headers=auth(tokens)).json()
    assert [(h["from_status"], h["to_status"]) for h in hist] == [(None, "vigente"), ("vigente", "critico")]
    audit = client.get("/api/v1/audit", headers=auth(tokens), params={"action": "obligation.updated"}).json()["items"]
    assert audit[0]["before"]["status"] == "vigente"
    assert audit[0]["after"]["status"] == "critico"


def test_validation_errors(client):
    tokens = register(client)
    bad_dates = _payload(client, tokens, start_date=(date.today() + timedelta(days=100)).isoformat())
    assert client.post("/api/v1/obligations", json=bad_dates, headers=auth(tokens)).status_code == 422
    custom = _payload(client, tokens, periodicity="personalizada")
    assert client.post("/api/v1/obligations", json=custom, headers=auth(tokens)).status_code == 422
    neg = _payload(client, tokens, estimated_value="-5")
    assert client.post("/api/v1/obligations", json=neg, headers=auth(tokens)).status_code == 422


def test_duplicate_code_conflict(client):
    tokens = register(client)
    _create(client, tokens, code="POL-001")
    r = client.post(
        "/api/v1/obligations", json=_payload(client, tokens, code="POL-001", name="Otra"), headers=auth(tokens)
    )
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "duplicate_code"


def test_duplicate_archive_cancel_restore(client):
    tokens = register(client)
    o = _create(client, tokens, code="POL-9")
    copy = client.post(f"/api/v1/obligations/{o['id']}/duplicate", headers=auth(tokens)).json()
    assert copy["name"] == "Póliza todo riesgo (copia)"
    assert copy["code"] is None
    assert copy["tags"] == ["seguros", "sede"]
    r = client.post(
        f"/api/v1/obligations/{o['id']}/cancel", json={"reason": "Se vendió el activo"}, headers=auth(tokens)
    )
    assert r.json()["lifecycle"] == "cancelada"
    assert r.json()["status"] == "inactivo"
    # No se edita una obligación inactiva
    assert client.patch(f"/api/v1/obligations/{o['id']}", json={"name": "X1"}, headers=auth(tokens)).status_code == 409
    listed = client.get("/api/v1/obligations", headers=auth(tokens)).json()
    assert [i["id"] for i in listed["items"]] == [copy["id"]]
    canceled = client.get("/api/v1/obligations", params={"lifecycle": "cancelada"}, headers=auth(tokens)).json()
    assert canceled["total"] == 1
    r = client.post(f"/api/v1/obligations/{o['id']}/restore", headers=auth(tokens))
    assert r.json()["lifecycle"] == "activa"


def test_filters_search_sort_and_pagination(client, owner_engine):
    tokens = register(client)
    _upgrade(owner_engine)
    ssl = _category(client, tokens, "Certificados SSL")
    _create(client, tokens, name="SSL tienda", category_id=ssl, days=10, provider="Let's Encrypt")
    _create(client, tokens, name="Póliza A", days=90)
    _create(client, tokens, name="Póliza B", days=-3, tags=["urgente"])
    h = auth(tokens)
    assert client.get("/api/v1/obligations", params={"q": "encrypt"}, headers=h).json()["total"] == 1
    assert client.get("/api/v1/obligations", params={"category_id": ssl}, headers=h).json()["total"] == 1
    assert client.get("/api/v1/obligations", params={"status": ["vencido", "alerta"]}, headers=h).json()["total"] == 2
    assert client.get("/api/v1/obligations", params={"tag": "urgente"}, headers=h).json()["total"] == 1
    assert client.get("/api/v1/obligations", params={"unassigned": True}, headers=h).json()["total"] == 3
    page = client.get("/api/v1/obligations", params={"page_size": 2, "sort": "due_date"}, headers=h).json()
    assert page["total"] == 3 and len(page["items"]) == 2
    assert page["items"][0]["name"] == "Póliza B"
    summary = client.get("/api/v1/obligations/summary", headers=h).json()
    assert summary == {"total": 3, "by_status": {"alerta": 1, "vigente": 1, "vencido": 1}}


def test_comments(client):
    tokens = register(client)
    o = _create(client, tokens)
    r = client.post(
        f"/api/v1/obligations/{o['id']}/comments",
        json={"body": "Pedí cotización a la aseguradora"},
        headers=auth(tokens),
    )
    assert r.status_code == 201
    assert r.json()["author"]["email"] == "ana@empresauno.co"
    assert len(client.get(f"/api/v1/obligations/{o['id']}/comments", headers=auth(tokens)).json()) == 1


def test_owner_must_be_member_and_bulk_assign(client, owner_engine):
    a = register(client)
    b = register(client, company_name="Empresa Dos SAS", email="beto@empresados.co", admin_name="Beto Dos")
    _upgrade(owner_engine)
    me_a = client.get("/api/v1/auth/me", headers=auth(a)).json()
    me_b = client.get("/api/v1/auth/me", headers=auth(b)).json()
    # Un usuario de otra organización no puede ser responsable
    r = client.post("/api/v1/obligations", json=_payload(client, a, owner_id=me_b["id"]), headers=auth(a))
    assert r.status_code == 422
    o1, o2 = _create(client, a, name="Uno"), _create(client, a, name="Dos")
    r = client.post(
        "/api/v1/obligations/bulk",
        json={"ids": [o1["id"], o2["id"]], "action": "assign_owner", "owner_id": me_a["id"]},
        headers=auth(a),
    )
    assert r.json() == {"updated": 2}
    assert client.get("/api/v1/obligations", params={"owner_id": me_a["id"]}, headers=auth(a)).json()["total"] == 2


def test_cannot_use_other_tenant_category(client):
    a = register(client)
    b = register(client, company_name="Empresa Dos SAS", email="beto@empresados.co", admin_name="Beto Dos")
    cat_b = _category(client, b)
    r = client.post("/api/v1/obligations", json=_payload(client, a, category_id=cat_b), headers=auth(a))
    assert r.status_code == 422


def test_obligations_isolated_between_tenants(client):
    a = register(client)
    b = register(client, company_name="Empresa Dos SAS", email="beto@empresados.co", admin_name="Beto Dos")
    oa = _create(client, a)
    hb = auth(b)
    assert client.get(f"/api/v1/obligations/{oa['id']}", headers=hb).status_code == 404
    assert client.patch(f"/api/v1/obligations/{oa['id']}", json={"name": "Hackeada"}, headers=hb).status_code == 404
    assert client.delete(f"/api/v1/obligations/{oa['id']}", headers=hb).status_code == 404
    assert client.post(f"/api/v1/obligations/{oa['id']}/archive", headers=hb).status_code == 404
    assert client.post(f"/api/v1/obligations/{oa['id']}/comments", json={"body": "x"}, headers=hb).status_code == 404
    assert client.get(f"/api/v1/obligations/{oa['id']}/history", headers=hb).status_code == 404
    r = client.post("/api/v1/obligations/bulk", json={"ids": [oa["id"]], "action": "archive"}, headers=hb)
    assert r.json() == {"updated": 0}
    assert client.get("/api/v1/obligations", headers=hb).json()["total"] == 0
    assert "Póliza" not in client.get("/api/v1/obligations/export.csv", headers=hb).text
    assert client.get(f"/api/v1/obligations/{oa['id']}", headers=auth(a)).json()["lifecycle"] == "activa"


def test_csv_export_neutralizes_formulas(client):
    tokens = register(client)
    _create(client, tokens, name='=HYPERLINK("http://malo")', provider="+cmd", days=-1)
    r = client.get("/api/v1/obligations/export.csv", headers=auth(tokens))
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    body = r.text
    assert "'=HYPERLINK" in body
    assert "'+cmd" in body
    assert ";-1;" in body  # los números negativos se exportan como número
    actions = [i["action"] for i in client.get("/api/v1/audit", headers=auth(tokens)).json()["items"]]
    assert "obligation.exported" in actions


def test_roles_on_obligations(client, owner_engine):
    admin = register(client)
    _upgrade(owner_engine)
    o = _create(client, admin)

    def invite(email, role):
        client.post(
            "/api/v1/users/invite", json={"email": email, "full_name": "Persona", "role": role}, headers=auth(admin)
        )
        return client.post(
            "/api/v1/auth/accept-invite", json={"token": token_from_outbox("invite"), "password": "ClaveInvitada123"}
        ).json()

    gestor, consulta, auditor = (
        invite("g@empresauno.co", "gestor"),
        invite("c@empresauno.co", "consulta"),
        invite("a@empresauno.co", "auditor"),
    )
    # Consulta y auditor leen pero no modifican
    for t in (consulta, auditor):
        assert client.get(f"/api/v1/obligations/{o['id']}", headers=auth(t)).status_code == 200
        assert (
            client.patch(f"/api/v1/obligations/{o['id']}", json={"name": "Cambio"}, headers=auth(t)).status_code == 403
        )
        assert client.post("/api/v1/obligations", json=_payload(client, admin), headers=auth(t)).status_code == 403
    assert client.get("/api/v1/obligations/export.csv", headers=auth(consulta)).status_code == 403
    assert client.get("/api/v1/obligations/export.csv", headers=auth(auditor)).status_code == 200
    # Gestor crea y edita pero no elimina ni administra catálogos
    assert (
        client.patch(f"/api/v1/obligations/{o['id']}", json={"name": "Cambio"}, headers=auth(gestor)).status_code == 200
    )
    assert client.delete(f"/api/v1/obligations/{o['id']}", headers=auth(gestor)).status_code == 403
    assert client.post("/api/v1/locations", json={"name": "Sede Norte"}, headers=auth(gestor)).status_code == 403
    assert client.delete(f"/api/v1/obligations/{o['id']}", headers=auth(admin)).status_code == 204
    assert client.get(f"/api/v1/obligations/{o['id']}", headers=auth(admin)).status_code == 404


def test_catalog_crud(client):
    tokens = register(client)
    h = auth(tokens)
    r = client.post("/api/v1/locations", json={"name": "Sede Principal", "city": "Bogotá"}, headers=h)
    assert r.status_code == 201
    assert client.post("/api/v1/locations", json={"name": "sede principal"}, headers=h).status_code == 409
    loc = r.json()
    assert client.post("/api/v1/departments", json={"name": "Tecnología"}, headers=h).status_code == 201
    r = client.patch(f"/api/v1/locations/{loc['id']}", json={"is_active": False}, headers=h)
    assert r.json()["is_active"] is False
    assert client.get("/api/v1/locations", headers=h).json() == []
    assert len(client.get("/api/v1/locations", params={"include_inactive": True}, headers=h).json()) == 1
    # Una sede inactiva no se puede asignar
    r = client.post("/api/v1/obligations", json=_payload(client, tokens, location_id=loc["id"]), headers=h)
    assert r.status_code == 422
