"""Matriz de roles y permisos del MVP (ver ADR-005)."""

from enum import StrEnum


class Role(StrEnum):
    ADMIN = "admin"
    GESTOR = "gestor"
    CONSULTA = "consulta"
    AUDITOR = "auditor"


ROLE_LABELS = {
    Role.ADMIN: "Administrador",
    Role.GESTOR: "Gestor",
    Role.CONSULTA: "Consulta",
    Role.AUDITOR: "Auditor",
}


class Perm(StrEnum):
    TENANT_READ = "tenant:read"
    TENANT_UPDATE = "tenant:update"
    USERS_READ = "users:read"
    USERS_MANAGE = "users:manage"
    OBLIGATIONS_READ = "obligations:read"
    OBLIGATIONS_WRITE = "obligations:write"
    OBLIGATIONS_DELETE = "obligations:delete"
    RENEWALS_WRITE = "renewals:write"
    CATALOG_MANAGE = "catalog:manage"
    ALERTS_CONFIGURE = "alerts:configure"
    REPORTS_READ = "reports:read"
    EXPORT = "data:export"
    IMPORT = "data:import"
    AUDIT_READ = "audit:read"
    SUBSCRIPTION_MANAGE = "subscription:manage"


_READ = {Perm.TENANT_READ, Perm.OBLIGATIONS_READ, Perm.REPORTS_READ}

ROLE_PERMISSIONS: dict[Role, frozenset[Perm]] = {
    Role.ADMIN: frozenset(Perm),
    Role.GESTOR: frozenset(
        _READ
        | {
            Perm.USERS_READ,
            Perm.OBLIGATIONS_WRITE,
            Perm.RENEWALS_WRITE,
            Perm.EXPORT,
            Perm.IMPORT,
        }
    ),
    Role.CONSULTA: frozenset(_READ),
    Role.AUDITOR: frozenset(_READ | {Perm.AUDIT_READ, Perm.EXPORT, Perm.USERS_READ}),
}


def has_permission(role: str, perm: Perm) -> bool:
    try:
        return perm in ROLE_PERMISSIONS[Role(role)]
    except ValueError:
        return False


def permissions_for(role: str) -> list[str]:
    try:
        return sorted(p.value for p in ROLE_PERMISSIONS[Role(role)])
    except ValueError:
        return []
