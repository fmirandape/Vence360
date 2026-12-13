import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, status

from app.api.deps import TenantContext, request_meta, require
from app.integrations.email import send_email
from app.schemas.user import InviteRequest, MemberOut, MemberUpdate
from app.security.rbac import ROLE_LABELS, Perm
from app.services import user_service
from app.services.context import RequestMeta

router = APIRouter(prefix="/users", tags=["usuarios"])


@router.get("/roles", summary="Roles disponibles en la organización")
def roles() -> list[dict]:
    return [{"code": r.value, "label": label} for r, label in ROLE_LABELS.items()]


@router.get("", response_model=list[MemberOut])
def list_users(ctx: TenantContext = Depends(require(Perm.USERS_READ))):
    return user_service.list_members(ctx.db, ctx.tenant_id)


@router.post("/invite", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def invite_user(
    data: InviteRequest,
    bg: BackgroundTasks,
    ctx: TenantContext = Depends(require(Perm.USERS_MANAGE)),
    meta: RequestMeta = Depends(request_meta),
):
    member, mails = user_service.invite(ctx.db, ctx.tenant_id, ctx.user, data, meta)
    for m in mails:
        bg.add_task(send_email, m)
    return member


@router.patch("/{membership_id}", response_model=MemberOut)
def update_user(
    membership_id: uuid.UUID,
    data: MemberUpdate,
    ctx: TenantContext = Depends(require(Perm.USERS_MANAGE)),
    meta: RequestMeta = Depends(request_meta),
):
    return user_service.update_member(ctx.db, ctx.tenant_id, ctx.user, membership_id, data, meta)
