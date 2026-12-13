def test_health(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.headers["X-Correlation-ID"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_correlation_id_is_propagated(client):
    r = client.get("/api/v1/health", headers={"X-Correlation-ID": "prueba-1234"})
    assert r.headers["X-Correlation-ID"] == "prueba-1234"


def test_ready_checks_database(client):
    r = client.get("/api/v1/ready")
    assert r.json()["checks"]["database"] == "ok"


def test_metrics_requires_token(client):
    assert client.get("/api/v1/metrics").status_code == 401
    r = client.get("/api/v1/metrics", headers={"Authorization": "Bearer test-metrics-token"})
    assert r.status_code == 200
    assert "vence360_http_requests_total" in r.text


def test_public_plans(client):
    plans = client.get("/api/v1/public/plans").json()
    assert [p["code"] for p in plans] == ["free", "basico", "profesional", "empresarial"]
    assert plans[1]["price_monthly"] == "29900.00"


def test_error_format(client):
    r = client.get("/api/v1/no-existe")
    assert r.status_code == 404
    body = r.json()
    assert body["error"]["code"] == "not_found"
    assert body["correlation_id"]
