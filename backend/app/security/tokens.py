import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import get_settings
from app.core.errors import UnauthorizedError


def create_access_token(user_id: uuid.UUID) -> tuple[str, int]:
    s = get_settings()
    now = datetime.now(UTC)
    expires = timedelta(minutes=s.access_token_minutes)
    payload = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int((now + expires).timestamp()),
        "jti": uuid.uuid4().hex,
        "type": "access",
        "iss": "vence360",
    }
    return jwt.encode(payload, s.secret_key, algorithm=s.jwt_algorithm), int(expires.total_seconds())


def decode_access_token(token: str) -> dict:
    s = get_settings()
    try:
        payload = jwt.decode(
            token,
            s.secret_key,
            algorithms=[s.jwt_algorithm],
            issuer="vence360",
            options={"require": ["sub", "exp", "iat", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("La sesión expiró", code="token_expired") from exc
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Token inválido", code="invalid_token") from exc
    if payload.get("type") != "access":
        raise UnauthorizedError("Token inválido", code="invalid_token")
    return payload


def new_opaque_token() -> tuple[str, str]:
    """Devuelve (token en claro para el cliente, hash SHA-256 para la base de datos)."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_opaque_token(raw)


def hash_opaque_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()
