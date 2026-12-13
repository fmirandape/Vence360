"""Renovaciones, tablero y calendario."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from conftest import auth, register, token_from_outbox
from sqlalchemy import text

from app.services import notification_engine as ne
from app.services.expiry import today_in

TODAY = today_in("America/Bogota")


def _cat(client, tokens, name="Pólizas"):
    return next(c["id"] for c in client.get("/api/v1/categories", headers=auth(tokens)).json() if c["name"] == name)


def _create(client, tokens, days=10, name="Póliza todo riesgo", category="Pólizas", **kw):
    data = {
        "name": name,
        "category_id": _cat(client, tokens, category),
        "due_date": (TODAY + timedelta(days=days)).isoformat(),
    }
    data.update(kw)
    r = client.post("/api/v1/obligations", json=data, headers=auth(tokens))
    assert r.status_code == 201, r.text
    return r.json()


def _upgrade(owner_engine):
    with owner_engine.begin() as conn:
        conn.execute(text("UPDATE subscriptions SET plan_id = (SELECT id FROM plans WHERE code = 'profesional')"))


def _invite(client, admin, email, role):
    r = client.post(
        "/api/v1/users/invite",
        json={"email": email, "full_name": "Persona Invitada", "role": role},
        headers=auth(admin),
    )
    assert r.status_code == 201, r.text
    r = client.post(
        "/api/v1/auth/accept-invite", json={"token": token_from_outbox("invite"), "password": "ClaveInvitada123"}
    )
    return r.json()


# --------------------------------------------------------------------------- renovaciones


def test_renew_with_periodicity_suggestion(client, owner_engine):
    admin = register(client)
    o = _create(client, admin, days=5, periodicity="anual", estimated_value="1200000")
    assert o["status"] == "critico"
    s = client.get(f"/api/v1/obligations/{o['id']}/renewal-suggestion", headers=auth(admin)).json()
    old_due = date.fromisoformat(o["due_date"])
    assert s["suggested_due_date"] == old_due.replace(year=old_due.year + 1).isoformat() or old_due.month == 2

    r = client.post(
        f"/api/v1/obligations/{o['id']}/renew",
        json={"actual_cost": "1350000", "reference": "PÓL-2027-001", "provider": "Aseguradora Ficticia SA"},
        headers=auth(admin),
    )
    assert r.status_code == 200, r.text
    renewed = r.json()
    assert renewed["due_date"] == s["suggested_due_date"]
    assert renewed["status"] == "vigente"
    assert renewed["renewal_date"] == TODAY.isoformat()
    assert renewed["provider"] == "Aseguradora Ficticia SA"

    hist = client.get(f"/api/v1/obligations/{o['id']}/renewals", headers=auth(admin)).json()
    assert len(hist) == 1
    assert hist[0]["previous_due_date"] == o["due_date"]
    assert hist[0]["actual_cost"] == "1350000.00"
    assert hist[0]["renewed_by"]["email"] == "ana@empresauno.co"
    states = client.get(f"/api/v1/obligations/{o['id']}/history", headers=auth(admin)).json()
    assert states[-1]["reason"].startswith("Renovación:") and states[-1]["to_status"] == "vigente"
    audit = client.get("/api/v1/audit", headers=auth(admin)).json()["items"]
    assert any(e["action"] == "obligation.renewed" for e in audit)


def test_month_end_anchor_is_kept_across_renewals(client):
    admin = register(client)
    o = _create(client, admin, days=0, periodicity="mensual", due_date="2027-01-31")
    r1 = client.post(f"/api/v1/obligations/{o['id']}/renew", json={}, headers=auth(admin)).json()
    assert r1["due_date"] == "2027-02-28"
    r2 = client.post(f"/api/v1/obligations/{o['id']}/renew", json={}, headers=auth(admin)).json()
    assert r2["due_date"] == "2027-03-31"  # vuelve al día 31 original


def test_renew_validations(client):
    admin = register(client)
    once = _create(client, admin, days=3)
    r = client.post(f"/api/v1/obligations/{once['id']}/renew", json={}, headers=auth(admin))
    assert r.status_code == 422 and "única vez" in r.json()["error"]["message"]
    r = client.post(
        f"/api/v1/obligations/{once['id']}/renew", json={"new_due_date": once["due_date"]}, headers=auth(admin)
    )
    assert r.status_code == 422
    future = (TODAY + timedelta(days=2)).isoformat()
    r = client.post(
        f"/api/v1/obligations/{once['id']}/renew",
        json={"new_due_date": "2099-01-01", "renewed_on": future},
        headers=auth(admin),
    )
    assert r.status_code == 422
    r = client.post(f"/api/v1/obligations/{once['id']}/renew", json={"new_due_date": "2099-01-01"}, headers=auth(admin))
    assert r.status_code == 200 and r.json()["due_date"] == "2099-01-01"
    client.post(f"/api/v1/obligations/{once['id']}/archive", headers=auth(admin))
    r = client.post(f"/api/v1/obligations/{once['id']}/renew", json={"new_due_date": "2100-01-01"}, headers=auth(admin))
    assert r.status_code == 409


def test_renewal_permissions_and_isolation(client, owner_engine):
    admin = register(client)
    _upgrade(owner_engine)
    consulta = _invite(client, admin, "carlos@empresauno.co", "consulta")
    gestor = _invite(client, admin, "gina@empresauno.co", "gestor")
    o = _create(client, admin, days=3, periodicity="mensual")
    assert client.post(f"/api/v1/obligations/{o['id']}/renew", json={}, headers=auth(consulta)).status_code == 403
    assert client.post(f"/api/v1/obligations/{o['id']}/renew", json={}, headers=auth(gestor)).status_code == 200

    other = register(client, company_name="Empresa Dos SAS", tax_id="900999888-1", email="bruno@empresados.co")
    assert client.post(f"/api/v1/obligations/{o['id']}/renew", json={}, headers=auth(other)).status_code == 404
    assert client.get(f"/api/v1/obligations/{o['id']}/renewals", headers=auth(other)).status_code == 404
    assert client.get("/api/v1/renewals", headers=auth(other)).json()["total"] == 0
    page = client.get("/api/v1/renewals", headers=auth(admin)).json()
    assert page["total"] == 1 and page["items"][0]["obligation_name"] == "Póliza todo riesgo"


def test_renewals_are_append_only(client, owner_engine):
    admin = register(client)
    o = _create(client, admin, days=3, periodicity="mensual")
    client.post(f"/api/v1/obligations/{o['id']}/renew", json={}, headers=auth(admin))
    from app.core.db import SessionLocal, set_tenant_context

    with owner_engine.connect() as conn:
        tid = conn.execute(text("SELECT id FROM tenants")).scalar()
    with SessionLocal() as db:
        set_tenant_context(db, tid)
        assert db.execute(text("SELECT count(*) FROM obligation_renewals")).scalar() == 1
        try:
            db.execute(text("UPDATE obligation_renewals SET notes = 'x'"))
            raise AssertionError("La aplicación no debería poder modificar renovaciones")
        except Exception as exc:
            assert "permission denied" in str(exc)


def test_renewal_replaces_pending_alerts(client, owner_engine, outbox):
    admin = register(client)
    o = _create(client, admin, days=3, periodicity="anual")
    noon = datetime.combine(TODAY, time(12), ZoneInfo("America/Bogota")).astimezone(UTC)
    assert ne.run_engine(now=noon).queued == 2
    client.post(f"/api/v1/obligations/{o['id']}/renew", json={}, headers=auth(admin))
    outbox.clear()
    res = ne.dispatch(now=noon)
    assert res["sent"] == 0 and res["skipped"] == 1  # el correo del vencimiento anterior ya no aplica
    assert [m for m in outbox if m.tags.get("kind") == "obligation_alert"] == []


# --------------------------------------------------------------------------- tablero y calendario


def test_dashboard_indicators(client, owner_engine):
    admin = register(client)
    _upgrade(owner_engine)
    _create(client, admin, days=-3, name="Vencida", estimated_value="100")
    _create(client, admin, days=5, name="Crítica", estimated_value="2000000")
    _create(client, admin, days=20, name="Próxima", category="Contratos", estimated_value="500000")
    _create(client, admin, days=200, name="Lejana", category="Contratos", estimated_value="999")
    arch = _create(client, admin, days=2, name="Archivada")
    client.post(f"/api/v1/obligations/{arch['id']}/archive", headers=auth(admin))
    ren = _create(client, admin, days=1, name="Renovable", periodicity="anual")
    client.post(f"/api/v1/obligations/{ren['id']}/renew", json={"actual_cost": "300000"}, headers=auth(admin))

    d = client.get("/api/v1/dashboard", headers=auth(admin)).json()
    assert d["total_active"] == 5
    assert d["by_status"] == {"vencido": 1, "critico": 1, "proximo": 1, "vigente": 2}
    assert d["due_next_30"] == 2
    assert d["unassigned"] == 5
    assert d["value_due_90_cop"] == "2500000.00"
    assert d["renewals_last_30"] == 1 and d["renewals_cost_last_30_cop"] == "300000.00"
    assert [x["name"] for x in d["overdue"]] == ["Vencida"]
    assert [x["name"] for x in d["upcoming"]][:2] == ["Crítica", "Próxima"]
    cats = {c["name"]: (c["total"], c["at_risk"]) for c in d["by_category"]}
    assert cats["Pólizas"] == (3, 2) and cats["Contratos"] == (2, 0)
    assert len(d["next_12_months"]) == 12 and sum(m["total"] for m in d["next_12_months"]) >= 3


def test_dashboard_isolation(client):
    a = register(client)
    _create(client, a, days=5)
    b = register(client, company_name="Empresa Dos SAS", tax_id="900999888-1", email="bruno@empresados.co")
    d = client.get("/api/v1/dashboard", headers=auth(b)).json()
    assert d["total_active"] == 0 and d["upcoming"] == []
    cal = client.get(f"/api/v1/calendar?start={TODAY}&end={TODAY + timedelta(days=30)}", headers=auth(b)).json()
    assert cal == []


def test_calendar_range_and_filters(client, owner_engine):
    admin = register(client)
    _upgrade(owner_engine)
    gestor = _invite(client, admin, "gina@empresauno.co", "gestor")
    gid = client.get("/api/v1/auth/me", headers=auth(gestor)).json()["id"]
    _create(client, admin, days=2, name="Obligación A")
    _create(client, admin, days=10, name="Obligación B", owner_id=gid)
    _create(client, admin, days=60, name="Obligación C")
    start, end = TODAY, TODAY + timedelta(days=30)
    cal = client.get(f"/api/v1/calendar?start={start}&end={end}", headers=auth(admin)).json()
    assert [c["name"] for c in cal] == ["Obligación A", "Obligación B"]
    assert cal[1]["owner_name"] == "Persona Invitada" and cal[0]["days_remaining"] == 2
    mine = client.get(f"/api/v1/calendar?start={start}&end={end}&mine=true", headers=auth(gestor)).json()
    assert [c["name"] for c in mine] == ["Obligación B"]
    r = client.get(f"/api/v1/calendar?start={start}&end={start + timedelta(days=200)}", headers=auth(admin))
    assert r.status_code == 400
