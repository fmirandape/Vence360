"""Pruebas contra PostgreSQL real.

La aplicación se conecta con el rol sin privilegios (vence360_app) para que las
políticas RLS se ejerzan de verdad. Variables esperadas:
  TEST_DATABASE_URL            rol de aplicación
  TEST_DATABASE_MIGRATION_URL  rol dueño (migraciones y limpieza)
"""

import os

os.environ.setdefault(
    "TEST_DATABASE_URL", "postgresql+psycopg://vence360_app:vence360_app@localhost:5432/vence360_test"
)
os.environ.setdefault(
    "TEST_DATABASE_MIGRATION_URL", "postgresql+psycopg://vence360:vence360@localhost:5432/vence360_test"
)
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["DATABASE_MIGRATION_URL"] = os.environ["TEST_DATABASE_MIGRATION_URL"]
os.environ["ENVIRONMENT"] = "test"
os.environ["SECRET_KEY"] = "clave-de-pruebas-solo-para-tests-0123456789"
os.environ["EMAIL_BACKEND"] = "memory"
os.environ["RATE_LIMIT_BACKEND"] = "memory"
os.environ["METRICS_TOKEN"] = "test-metrics-token"
os.environ["FRONTEND_URL"] = "http://testserver"

import re  # noqa: E402

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

from app.integrations import email as email_mod  # noqa: E402
from app.main import app  # noqa: E402
from app.security.rate_limit import memory_limiter  # noqa: E402

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLES = [
    "contact_requests",
    "import_jobs",
    "obligation_renewals",
    "notification_logs",
    "notification_queue",
    "notification_preferences",
    "system_settings",
    "audit_logs",
    "auth_tokens",
    "consents",
    "subscriptions",
    "tenant_settings",
    "tenant_memberships",
    "users",
    "tenants",
]


@pytest.fixture(scope="session", autouse=True)
def _migrate():
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "migrations"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(scope="session")
def owner_engine():
    eng = create_engine(os.environ["TEST_DATABASE_MIGRATION_URL"])
    yield eng
    eng.dispose()


@pytest.fixture(autouse=True)
def _clean(owner_engine):
    with owner_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {', '.join(TABLES)} CASCADE"))
    email_mod.outbox.clear()
    memory_limiter.reset()
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def outbox():
    return email_mod.outbox


def token_from_outbox(kind: str) -> str:
    for msg in reversed(email_mod.outbox):
        if msg.tags.get("kind") == kind:
            return re.search(r"token=([A-Za-z0-9_\-]+)", msg.text).group(1)
    raise AssertionError(f"No hay correo de tipo {kind}")


def register_payload(**overrides) -> dict:
    data = {
        "company_name": "Empresa Uno SAS",
        "tax_id": "900123456-7",
        "sector": "Tecnología",
        "admin_name": "Ana Admin",
        "email": "ana@empresauno.co",
        "phone": "+57 300 000 0000",
        "password": "ClaveSegura123",
        "country": "CO",
        "timezone": "America/Bogota",
        "accept_terms": True,
        "accept_privacy": True,
    }
    data.update(overrides)
    return data


def register(client, **overrides) -> dict:
    r = client.post("/api/v1/auth/register", json=register_payload(**overrides))
    assert r.status_code == 201, r.text
    return r.json()


def auth(tokens: dict) -> dict:
    return {"Authorization": f"Bearer {tokens['access_token']}"}
