import hmac

import redis
from fastapi import APIRouter, Header, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import engine
from app.core.errors import UnauthorizedError

router = APIRouter(tags=["salud"])


@router.get("/health", summary="Proceso vivo")
def health() -> dict:
    return {"status": "ok", "service": "vence360-api"}


@router.get("/ready", summary="Dependencias listas (PostgreSQL y Redis)")
def ready(response: Response) -> dict:
    checks: dict[str, str] = {}
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "error"
    try:
        redis.Redis.from_url(get_settings().redis_url, socket_timeout=1).ping()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "error"
    ok = all(v == "ok" for v in checks.values())
    if not ok:
        response.status_code = 503
    return {"status": "ok" if ok else "degraded", "checks": checks}


@router.get("/metrics", summary="Métricas Prometheus (protegidas con METRICS_TOKEN)")
def metrics(authorization: str | None = Header(default=None)) -> Response:
    token = get_settings().metrics_token
    supplied = (authorization or "").removeprefix("Bearer ").strip()
    if not token or not hmac.compare_digest(supplied, token):
        raise UnauthorizedError("Token de métricas inválido")
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
