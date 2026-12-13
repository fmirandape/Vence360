"""Dependencias: usuario autenticado, contexto de tenant y permisos RBAC."""

import uuid
from dataclasses import dataclass

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db, set_tenant_context, set_user_context
from app.core.errors import ForbiddenError, NotFoundError, UnauthorizedError
from app.core.logging import tenant_id_var, user_id_var
from app.models import Tenant, TenantMembership, User
from app.security.rate_limit import check_rate_limit
from app.security.rbac import Perm, has_permission
from app.security.tokens import decode_access_token
from app.services.context import RequestMeta

bearer = HTTPBearer(auto_error=False)


def request_meta(request: Request) -> RequestMeta:
    # Detrás de Nginx, la IP real llega en X-Real-IP (configurado en el proxy)
    ip = request.headers.get("X-Real-IP") or (request.client.host if request.client else None)
    return RequestMeta(ip=ip, user_agent=request.headers.get("User-Agent"))


def auth_rate_limit(request: Request, meta: RequestMeta = Depends(request_meta)) -> None:
    limit = get_settings().auth_rate_limit_per_minute
    check_rate_limit(f"auth:{request.url.path}:{meta.ip}", limit)


def refresh_rate_limit(request: Request, meta: RequestMeta = Depends(request_meta)) -> None:
    check_rate_limit(f"auth:{request.url.path}:{meta.ip}", get_settings().refresh_rate_limit_per_minute)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    if creds is None or creds.scheme.lower() != "bearer":
        raise UnauthorizedError("Autenticación requerida")
    payload = decode_access_token(creds.credentials)
    try:
        user_id = uuid.UUID(payload["sub"])
    except ValueError as exc:
        raise UnauthorizedError("Token inválido", code="invalid_token") from exc
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("La cuenta no está activa", code="account_inactive")
    if user.password_changed_at and int(user.password_changed_at.timestamp()) > int(payload["iat"]):
        raise UnauthorizedError("La sesión expiró", code="token_expired")
    set_user_context(db, user.id)
    user_id_var.set(str(user.id))
    return user


@dataclass
class TenantContext:
    user: User
    tenant: Tenant
    membership: TenantMembership
    db: Session

    @property
    def tenant_id(self) -> uuid.UUID:
        return self.tenant.id

    @property
    def role(self) -> str:
        return self.membership.role


def get_tenant_context(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
) -> TenantContext:
    """Resuelve la organización activa SOLO a partir de una membresía activa del usuario."""
    query = select(TenantMembership).where(TenantMembership.user_id == user.id, TenantMembership.status == "active")
    if x_tenant_id:
        try:
            requested = uuid.UUID(x_tenant_id)
        except ValueError as exc:
            raise NotFoundError("Organización no encontrada") from exc
        query = query.where(TenantMembership.tenant_id == requested)
    membership = db.scalar(query.order_by(TenantMembership.created_at).limit(1))
    if membership is None:
        # 404 y no 403: no revelar si la organización existe
        raise NotFoundError("Organización no encontrada")
    tenant = db.get(Tenant, membership.tenant_id)
    if tenant is None or tenant.status != "active":
        raise ForbiddenError("La organización está suspendida", code="tenant_suspended")
    set_tenant_context(db, tenant.id)
    tenant_id_var.set(str(tenant.id))
    return TenantContext(user=user, tenant=tenant, membership=membership, db=db)


def require(perm: Perm):
    def _dep(ctx: TenantContext = Depends(get_tenant_context)) -> TenantContext:
        if not has_permission(ctx.role, perm):
            raise ForbiddenError("No tienes permiso para esta acción")
        return ctx

    return _dep


def require_superadmin(user: User = Depends(get_current_user)) -> User:
    if not user.is_superadmin:
        raise ForbiddenError("Solo para administradores de la plataforma")
    return user
