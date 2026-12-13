from fastapi import APIRouter, BackgroundTasks, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import auth_rate_limit, get_current_user, refresh_rate_limit, request_meta
from app.core.db import get_db, set_user_context
from app.integrations.email import OutgoingEmail, send_email
from app.models import Tenant, TenantMembership, User
from app.schemas.auth import (
    SECTORS,
    AcceptInviteRequest,
    ChangePasswordRequest,
    EmailRequest,
    LoginRequest,
    MembershipOut,
    MeOut,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenPair,
    TokenRequest,
)
from app.schemas.common import Message
from app.security.rate_limit import check_rate_limit
from app.security.rbac import permissions_for
from app.services import auth_service
from app.services.context import RequestMeta

router = APIRouter(prefix="/auth", tags=["autenticación"])


def _send(bg: BackgroundTasks, mails: list[OutgoingEmail]) -> None:
    for m in mails:
        bg.add_task(send_email, m)


@router.get("/sectors", summary="Sectores económicos para el registro")
def sectors() -> list[str]:
    return SECTORS


@router.post(
    "/register", response_model=TokenPair, status_code=status.HTTP_201_CREATED, dependencies=[Depends(auth_rate_limit)]
)
def register(
    data: RegisterRequest, bg: BackgroundTasks, db: Session = Depends(get_db), meta: RequestMeta = Depends(request_meta)
):
    """Crea la organización, el administrador y la suscripción inicial (plan Free en prueba)."""
    _, _, tokens, mails = auth_service.register(db, data, meta)
    _send(bg, mails)
    return tokens


@router.post("/login", response_model=TokenPair, dependencies=[Depends(auth_rate_limit)])
def login(data: LoginRequest, db: Session = Depends(get_db), meta: RequestMeta = Depends(request_meta)):
    check_rate_limit(f"login-email:{data.email.lower()}", 10)
    return auth_service.login(db, data.email, data.password, meta)


@router.post("/refresh", response_model=TokenPair, dependencies=[Depends(refresh_rate_limit)])
def refresh(data: RefreshRequest, db: Session = Depends(get_db), meta: RequestMeta = Depends(request_meta)):
    return auth_service.refresh(db, data.refresh_token, meta)


@router.post("/logout", response_model=Message)
def logout(
    data: RefreshRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    meta: RequestMeta = Depends(request_meta),
):
    auth_service.logout(db, data.refresh_token, user, meta)
    return Message(message="Sesión cerrada")


@router.post("/verify-email", response_model=Message, dependencies=[Depends(auth_rate_limit)])
def verify_email(data: TokenRequest, db: Session = Depends(get_db), meta: RequestMeta = Depends(request_meta)):
    auth_service.verify_email(db, data.token, meta)
    return Message(message="Correo verificado")


@router.post("/resend-verification", response_model=Message, dependencies=[Depends(auth_rate_limit)])
def resend_verification(
    bg: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    meta: RequestMeta = Depends(request_meta),
):
    _send(bg, auth_service.resend_verification(db, user, meta))
    return Message(message="Si tu correo no está verificado, te enviamos un nuevo enlace")


@router.post("/forgot-password", response_model=Message, dependencies=[Depends(auth_rate_limit)])
def forgot_password(
    data: EmailRequest, bg: BackgroundTasks, db: Session = Depends(get_db), meta: RequestMeta = Depends(request_meta)
):
    check_rate_limit(f"forgot:{data.email.lower()}", 3, 900)
    _send(bg, auth_service.forgot_password(db, data.email, meta))
    return Message(message="Si el correo está registrado, recibirás un enlace para restablecer la contraseña")


@router.post("/reset-password", response_model=Message, dependencies=[Depends(auth_rate_limit)])
def reset_password(
    data: ResetPasswordRequest, db: Session = Depends(get_db), meta: RequestMeta = Depends(request_meta)
):
    auth_service.reset_password(db, data.token, data.new_password, meta)
    return Message(message="Contraseña actualizada. Inicia sesión de nuevo.")


@router.post("/change-password", response_model=Message)
def change_password(
    data: ChangePasswordRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    meta: RequestMeta = Depends(request_meta),
):
    auth_service.change_password(db, user, data.current_password, data.new_password, meta)
    return Message(message="Contraseña actualizada. Inicia sesión de nuevo.")


@router.post("/accept-invite", response_model=TokenPair, dependencies=[Depends(auth_rate_limit)])
def accept_invite(data: AcceptInviteRequest, db: Session = Depends(get_db), meta: RequestMeta = Depends(request_meta)):
    return auth_service.accept_invite(db, data.token, data.full_name, data.password, meta)


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    set_user_context(db, user.id)
    rows = db.execute(
        select(TenantMembership, Tenant.name, Tenant.is_demo)
        .join(Tenant, Tenant.id == TenantMembership.tenant_id)
        .where(TenantMembership.user_id == user.id, TenantMembership.status == "active", Tenant.status == "active")
        .order_by(TenantMembership.created_at)
    ).all()
    return MeOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        is_superadmin=user.is_superadmin,
        email_verified=user.email_verified_at is not None,
        last_login_at=user.last_login_at,
        memberships=[
            MembershipOut(
                tenant_id=m.tenant_id,
                tenant_name=name,
                is_demo=bool(is_demo),
                role=m.role,
                permissions=permissions_for(m.role),
            )
            for m, name, is_demo in rows
        ],
    )
