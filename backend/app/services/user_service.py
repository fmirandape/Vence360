"""Gestión de usuarios de una organización."""

import uuid
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, PlanLimitError
from app.integrations.email import OutgoingEmail
from app.models import Subscription, Tenant, TenantMembership, User
from app.schemas.user import InviteRequest, MemberOut, MemberUpdate
from app.security.rbac import Role
from app.services import audit_service, auth_service, email_templates
from app.services.context import RequestMeta


def _to_out(m: TenantMembership) -> MemberOut:
    return MemberOut(
        membership_id=m.id,
        user_id=m.user_id,
        email=m.user.email,
        full_name=m.user.full_name,
        role=m.role,
        status=m.status,
        last_login_at=m.user.last_login_at,
        created_at=m.created_at,
    )


def current_subscription(db: Session, tenant_id: uuid.UUID) -> Subscription:
    sub = db.scalar(
        select(Subscription)
        .where(Subscription.tenant_id == tenant_id, Subscription.status != "canceled")
        .order_by(Subscription.created_at.desc())
        .limit(1)
    )
    if sub is None:
        raise NotFoundError("La organización no tiene una suscripción activa")
    return sub


def list_members(db: Session, tenant_id: uuid.UUID) -> list[MemberOut]:
    rows = db.scalars(
        select(TenantMembership).where(TenantMembership.tenant_id == tenant_id).order_by(TenantMembership.created_at)
    ).all()
    return [_to_out(m) for m in rows]


def _get_membership(db: Session, tenant_id: uuid.UUID, membership_id: uuid.UUID) -> TenantMembership:
    m = db.scalar(
        select(TenantMembership).where(TenantMembership.id == membership_id, TenantMembership.tenant_id == tenant_id)
    )
    if m is None:
        raise NotFoundError("Usuario no encontrado")
    return m


def invite(
    db: Session, tenant_id: uuid.UUID, inviter: User, data: InviteRequest, meta: RequestMeta
) -> tuple[MemberOut, list[OutgoingEmail]]:
    tenant = db.get(Tenant, tenant_id)
    if tenant is not None and tenant.is_demo:
        raise ForbiddenError(
            "La organización de demostración no envía invitaciones. Usa las cuentas de ejemplo.", code="demo_tenant"
        )
    sub = current_subscription(db, tenant_id)
    seats = db.scalar(
        select(func.count())
        .select_from(TenantMembership)
        .where(TenantMembership.tenant_id == tenant_id, TenantMembership.status != "disabled")
    )
    if seats >= sub.plan.max_users:
        raise PlanLimitError(
            f"Tu plan {sub.plan.name} permite {sub.plan.max_users} usuario(s). Cambia de plan para invitar más."
        )

    user = auth_service.get_user_by_email(db, data.email)
    if user is None:
        user = User(email=data.email.lower(), full_name=data.full_name.strip(), password_hash=None)
        db.add(user)
        db.flush()
    else:
        exists = db.scalar(
            select(TenantMembership).where(TenantMembership.tenant_id == tenant_id, TenantMembership.user_id == user.id)
        )
        if exists:
            raise ConflictError("Esta persona ya pertenece a la organización", code="already_member")

    membership = TenantMembership(
        tenant_id=tenant_id, user_id=user.id, role=data.role.value, status="invited", invited_by=inviter.id
    )
    db.add(membership)
    db.flush()
    raw = auth_service._new_token(
        db, user, "invite", timedelta(days=get_settings().invite_days), tenant_id=tenant_id, meta=meta
    )
    tenant = db.get(Tenant, tenant_id)
    audit_service.record(
        db,
        "user.invited",
        tenant_id=tenant_id,
        user_id=inviter.id,
        entity_type="membership",
        entity_id=membership.id,
        after={"email": user.email, "role": membership.role},
        meta=meta,
    )
    db.commit()
    db.refresh(membership)
    mail = email_templates.invite(user.email, user.full_name, tenant.name, inviter.full_name, raw)
    return _to_out(membership), [mail]


def update_member(
    db: Session, tenant_id: uuid.UUID, actor: User, membership_id: uuid.UUID, data: MemberUpdate, meta: RequestMeta
) -> MemberOut:
    m = _get_membership(db, tenant_id, membership_id)
    if m.user_id == actor.id:
        raise ForbiddenError("No puedes cambiar tu propio rol o estado", code="self_change")
    before = {"role": m.role, "status": m.status}
    new_role = data.role.value if data.role else m.role
    new_status = data.status or m.status
    if m.role == Role.ADMIN.value and m.status == "active" and (new_role != Role.ADMIN.value or new_status != "active"):
        admins = db.scalar(
            select(func.count())
            .select_from(TenantMembership)
            .where(
                TenantMembership.tenant_id == tenant_id,
                TenantMembership.role == Role.ADMIN.value,
                TenantMembership.status == "active",
            )
        )
        if admins <= 1:
            raise ConflictError("La organización debe conservar al menos un administrador activo", code="last_admin")
    if new_status == "active" and m.status == "invited":
        raise ConflictError("La persona debe aceptar la invitación primero", code="pending_invite")
    m.role = new_role
    m.status = new_status
    if new_status == "disabled":
        auth_service.revoke_all_sessions(db, m.user_id)
    audit_service.record(
        db,
        "user.permissions_changed",
        tenant_id=tenant_id,
        user_id=actor.id,
        entity_type="membership",
        entity_id=m.id,
        before=before,
        after={"role": m.role, "status": m.status},
        meta=meta,
    )
    db.commit()
    return _to_out(m)
