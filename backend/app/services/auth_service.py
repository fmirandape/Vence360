"""Autenticación: registro, sesiones, verificación, recuperación e invitaciones."""

import re
import secrets
import unicodedata
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import set_tenant_context, set_user_context
from app.core.errors import ConflictError, UnauthorizedError
from app.integrations.email import OutgoingEmail
from app.models import AuthToken, Consent, Plan, Subscription, Tenant, TenantMembership, TenantSettings, User
from app.schemas.auth import RegisterRequest, TokenPair
from app.security.passwords import hash_password, needs_rehash, verify_password
from app.security.rbac import Role
from app.security.tokens import create_access_token, hash_opaque_token, new_opaque_token
from app.services import audit_service, catalog_service, email_templates
from app.services.context import RequestMeta

TERMS_VERSION = "2026-12"
PRIVACY_VERSION = "2026-12"
INITIAL_PLAN_CODE = "free"


def _now() -> datetime:
    return datetime.now(UTC)


def _slugify(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")[:60] or "org"
    return f"{base}-{secrets.token_hex(3)}"


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == email.lower()))


def _new_token(db: Session, user: User, kind: str, ttl: timedelta, *, tenant_id=None, meta=None) -> str:
    raw, hashed = new_opaque_token()
    db.add(
        AuthToken(
            user_id=user.id,
            kind=kind,
            token_hash=hashed,
            tenant_id=tenant_id,
            expires_at=_now() + ttl,
            ip=meta.ip if meta else None,
            user_agent=(meta.user_agent or "")[:300] if meta else None,
        )
    )
    return raw


def _consume_token(db: Session, raw: str, kind: str) -> AuthToken:
    tok = db.scalar(
        select(AuthToken)
        .where(AuthToken.token_hash == hash_opaque_token(raw), AuthToken.kind == kind)
        .with_for_update()
    )
    if tok is None or tok.used_at is not None or tok.expires_at <= _now():
        raise UnauthorizedError("El enlace no es válido o ya expiró", code="invalid_token")
    tok.used_at = _now()
    return tok


def issue_tokens(db: Session, user: User, meta: RequestMeta | None = None) -> TokenPair:
    s = get_settings()
    access, expires_in = create_access_token(user.id)
    refresh = _new_token(db, user, "refresh", timedelta(days=s.refresh_token_days), meta=meta)
    return TokenPair(access_token=access, refresh_token=refresh, expires_in=expires_in)


def default_membership(db: Session, user: User) -> TenantMembership | None:
    set_user_context(db, user.id)
    return db.scalar(
        select(TenantMembership)
        .where(TenantMembership.user_id == user.id, TenantMembership.status == "active")
        .order_by(TenantMembership.created_at)
        .limit(1)
    )


# --------------------------------------------------------------------------- registro


def register(
    db: Session, data: RegisterRequest, meta: RequestMeta
) -> tuple[User, Tenant, TokenPair, list[OutgoingEmail]]:
    s = get_settings()
    if not (data.accept_terms and data.accept_privacy):
        raise ConflictError("Debes aceptar los términos y la política de tratamiento de datos", code="consent_required")
    if get_user_by_email(db, data.email):
        raise ConflictError(
            "Ya existe una cuenta con este correo. Inicia sesión o recupera tu contraseña.", code="email_taken"
        )

    plan = db.scalar(select(Plan).where(Plan.code == INITIAL_PLAN_CODE, Plan.is_active.is_(True)))
    if plan is None:
        raise RuntimeError("No existe el plan inicial; ejecuta las migraciones")

    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    set_tenant_context(db, tenant_id)
    set_user_context(db, user_id)

    tenant = Tenant(
        id=tenant_id,
        name=data.company_name.strip(),
        slug=_slugify(data.company_name),
        tax_id=data.tax_id,
        sector=data.sector,
        country=data.country,
        timezone=data.timezone,
        currency=s.default_currency,
    )
    user = User(
        id=user_id,
        email=data.email.lower(),
        full_name=data.admin_name.strip(),
        phone=data.phone,
        password_hash=hash_password(data.password),
        password_changed_at=_now(),
    )
    db.add_all([tenant, user])
    db.flush()
    db.add_all(
        [
            TenantSettings(tenant_id=tenant_id),
            TenantMembership(tenant_id=tenant_id, user_id=user_id, role=Role.ADMIN.value, status="active"),
            Subscription(
                tenant_id=tenant_id,
                plan_id=plan.id,
                status="trialing",
                trial_ends_at=_now() + timedelta(days=s.default_trial_days),
            ),
            Consent(user_id=user_id, kind="terms", version=TERMS_VERSION, ip=meta.ip),
            Consent(user_id=user_id, kind="privacy_policy", version=PRIVACY_VERSION, ip=meta.ip),
        ]
    )
    catalog_service.seed_default_categories(db, tenant_id)
    verify_raw = _new_token(db, user, "email_verify", timedelta(hours=s.email_verify_hours), meta=meta)
    tokens = issue_tokens(db, user, meta)
    user.last_login_at = _now()
    audit_service.record(
        db,
        "tenant.registered",
        tenant_id=tenant_id,
        user_id=user_id,
        entity_type="tenant",
        entity_id=tenant_id,
        after={"name": tenant.name, "plan": plan.code, "sector": tenant.sector},
        meta=meta,
    )
    db.commit()
    return user, tenant, tokens, [email_templates.verify_email(user.email, user.full_name, verify_raw)]


# --------------------------------------------------------------------------- sesiones


def login(db: Session, email: str, password: str, meta: RequestMeta) -> TokenPair:
    s = get_settings()
    user = get_user_by_email(db, email)
    if user is None:
        verify_password(password, None)  # iguala el tiempo de respuesta
        audit_service.record(
            db,
            "auth.login_failed",
            tenant_id=None,
            user_id=None,
            result="failure",
            after={"reason": "unknown_email"},
            meta=meta,
        )
        db.commit()
        raise UnauthorizedError("Correo o contraseña incorrectos", code="invalid_credentials")

    membership = default_membership(db, user)
    tenant_id = membership.tenant_id if membership else None

    if user.locked_until and user.locked_until > _now():
        audit_service.record(
            db, "auth.login_blocked", tenant_id=tenant_id, user_id=user.id, result="failure", meta=meta
        )
        db.commit()
        raise UnauthorizedError(
            f"Cuenta bloqueada temporalmente por intentos fallidos. Intenta en {s.login_lock_minutes} minutos o restablece tu contraseña.",
            code="account_locked",
        )

    if not verify_password(password, user.password_hash):
        user.failed_login_attempts += 1
        reason = "bad_password"
        if user.failed_login_attempts >= s.login_max_attempts:
            user.locked_until = _now() + timedelta(minutes=s.login_lock_minutes)
            user.failed_login_attempts = 0
            reason = "locked"
        audit_service.record(
            db,
            "auth.login_failed",
            tenant_id=tenant_id,
            user_id=user.id,
            result="failure",
            after={"reason": reason},
            meta=meta,
        )
        db.commit()
        raise UnauthorizedError("Correo o contraseña incorrectos", code="invalid_credentials")

    if not user.is_active or (membership is None and not user.is_superadmin):
        audit_service.record(
            db,
            "auth.login_failed",
            tenant_id=tenant_id,
            user_id=user.id,
            result="failure",
            after={"reason": "inactive"},
            meta=meta,
        )
        db.commit()
        raise UnauthorizedError("La cuenta no está activa", code="account_inactive")

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = _now()
    tokens = issue_tokens(db, user, meta)
    audit_service.record(db, "auth.login", tenant_id=tenant_id, user_id=user.id, meta=meta)
    db.commit()
    return tokens


def refresh(db: Session, raw: str, meta: RequestMeta) -> TokenPair:
    tok = db.scalar(
        select(AuthToken)
        .where(AuthToken.token_hash == hash_opaque_token(raw), AuthToken.kind == "refresh")
        .with_for_update()
    )
    if tok is None:
        raise UnauthorizedError("Sesión inválida", code="invalid_token")
    if tok.used_at is not None:
        # Reutilización de un refresh ya rotado: posible robo. Se revocan todas las sesiones.
        revoke_all_sessions(db, tok.user_id)
        audit_service.record(
            db, "auth.refresh_reuse_detected", tenant_id=None, user_id=tok.user_id, result="failure", meta=meta
        )
        db.commit()
        raise UnauthorizedError("Sesión inválida", code="invalid_token")
    if tok.expires_at <= _now():
        raise UnauthorizedError("La sesión expiró", code="token_expired")
    user = db.get(User, tok.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("La cuenta no está activa", code="account_inactive")
    tok.used_at = _now()
    tokens = issue_tokens(db, user, meta)
    db.commit()
    return tokens


def logout(db: Session, raw: str, user: User, meta: RequestMeta) -> None:
    tok = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == hash_opaque_token(raw), AuthToken.kind == "refresh", AuthToken.user_id == user.id
        )
    )
    if tok and tok.used_at is None:
        tok.used_at = _now()
    membership = default_membership(db, user)
    audit_service.record(
        db, "auth.logout", tenant_id=membership.tenant_id if membership else None, user_id=user.id, meta=meta
    )
    db.commit()


def revoke_all_sessions(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(AuthToken)
        .where(AuthToken.user_id == user_id, AuthToken.kind == "refresh", AuthToken.used_at.is_(None))
        .values(used_at=_now())
    )


# --------------------------------------------------------------------------- correo y contraseña


def verify_email(db: Session, raw: str, meta: RequestMeta) -> None:
    tok = _consume_token(db, raw, "email_verify")
    user = db.get(User, tok.user_id)
    user.email_verified_at = user.email_verified_at or _now()
    membership = default_membership(db, user)
    audit_service.record(
        db, "auth.email_verified", tenant_id=membership.tenant_id if membership else None, user_id=user.id, meta=meta
    )
    db.commit()


def resend_verification(db: Session, user: User, meta: RequestMeta) -> list[OutgoingEmail]:
    if user.email_verified_at:
        return []
    raw = _new_token(db, user, "email_verify", timedelta(hours=get_settings().email_verify_hours), meta=meta)
    db.commit()
    return [email_templates.verify_email(user.email, user.full_name, raw)]


def _only_demo_member(db: Session, user: User) -> bool:
    """Las cuentas de la organización de demostración no reciben correos reales."""
    set_user_context(db, user.id)
    flags = db.scalars(
        select(Tenant.is_demo)
        .join(TenantMembership, TenantMembership.tenant_id == Tenant.id)
        .where(TenantMembership.user_id == user.id, TenantMembership.status == "active")
    ).all()
    return bool(flags) and all(flags)


def forgot_password(db: Session, email: str, meta: RequestMeta) -> list[OutgoingEmail]:
    """Siempre responde igual para no revelar si el correo existe."""
    user = get_user_by_email(db, email)
    if user is None or not user.is_active or _only_demo_member(db, user):
        return []
    raw = _new_token(db, user, "password_reset", timedelta(minutes=get_settings().password_reset_minutes), meta=meta)
    membership = default_membership(db, user)
    audit_service.record(
        db,
        "auth.password_reset_requested",
        tenant_id=membership.tenant_id if membership else None,
        user_id=user.id,
        meta=meta,
    )
    db.commit()
    return [email_templates.reset_password(user.email, user.full_name, raw)]


def _set_password(db: Session, user: User, new_password: str) -> None:
    user.password_hash = hash_password(new_password)
    user.password_changed_at = _now()
    user.failed_login_attempts = 0
    user.locked_until = None
    revoke_all_sessions(db, user.id)


def reset_password(db: Session, raw: str, new_password: str, meta: RequestMeta) -> None:
    tok = _consume_token(db, raw, "password_reset")
    user = db.get(User, tok.user_id)
    _set_password(db, user, new_password)
    # El enlace llegó al correo, así que también lo verifica
    user.email_verified_at = user.email_verified_at or _now()
    membership = default_membership(db, user)
    audit_service.record(
        db, "auth.password_reset", tenant_id=membership.tenant_id if membership else None, user_id=user.id, meta=meta
    )
    db.commit()


def change_password(db: Session, user: User, current: str, new_password: str, meta: RequestMeta) -> None:
    if not verify_password(current, user.password_hash):
        raise UnauthorizedError("La contraseña actual no es correcta", code="invalid_credentials")
    _set_password(db, user, new_password)
    membership = default_membership(db, user)
    audit_service.record(
        db, "auth.password_changed", tenant_id=membership.tenant_id if membership else None, user_id=user.id, meta=meta
    )
    db.commit()


# --------------------------------------------------------------------------- invitaciones


def accept_invite(db: Session, raw: str, full_name: str | None, password: str | None, meta: RequestMeta) -> TokenPair:
    tok = _consume_token(db, raw, "invite")
    user = db.get(User, tok.user_id)
    set_tenant_context(db, tok.tenant_id)
    set_user_context(db, user.id)
    membership = db.scalar(
        select(TenantMembership).where(TenantMembership.tenant_id == tok.tenant_id, TenantMembership.user_id == user.id)
    )
    if membership is None or membership.status == "disabled":
        raise UnauthorizedError("La invitación ya no es válida", code="invalid_token")
    if user.password_hash is None:
        if not password:
            raise ConflictError("Define una contraseña para activar tu cuenta", code="password_required")
        user.password_hash = hash_password(password)
        user.password_changed_at = _now()
        db.add(Consent(user_id=user.id, kind="privacy_policy", version=PRIVACY_VERSION, ip=meta.ip))
    if full_name:
        user.full_name = full_name.strip()
    user.email_verified_at = user.email_verified_at or _now()
    membership.status = "active"
    user.last_login_at = _now()
    tokens = issue_tokens(db, user, meta)
    audit_service.record(
        db,
        "user.invite_accepted",
        tenant_id=tok.tenant_id,
        user_id=user.id,
        entity_type="membership",
        entity_id=membership.id,
        meta=meta,
    )
    db.commit()
    return tokens
