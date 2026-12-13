from zoneinfo import available_timezones

from fastapi import APIRouter, Depends

from app.api.deps import TenantContext, request_meta, require
from app.core.errors import AppError
from app.models import TenantSettings
from app.schemas.tenant import SubscriptionOut, TenantOut, TenantSettingsOut, TenantSettingsUpdate, TenantUpdate
from app.security.rbac import Perm
from app.services import audit_service, user_service
from app.services.context import RequestMeta

router = APIRouter(prefix="/tenants", tags=["organizaciones"])


@router.get("/current", response_model=TenantOut)
def current(ctx: TenantContext = Depends(require(Perm.TENANT_READ))):
    return ctx.tenant


@router.patch("/current", response_model=TenantOut)
def update_current(
    data: TenantUpdate,
    ctx: TenantContext = Depends(require(Perm.TENANT_UPDATE)),
    meta: RequestMeta = Depends(request_meta),
):
    changes = data.model_dump(exclude_unset=True)
    if "timezone" in changes and changes["timezone"] not in available_timezones():
        raise AppError("Zona horaria inválida", code="validation_error")
    before = {k: getattr(ctx.tenant, k) for k in changes}
    for k, v in changes.items():
        setattr(ctx.tenant, k, v)
    audit_service.record(
        ctx.db,
        "tenant.updated",
        tenant_id=ctx.tenant_id,
        user_id=ctx.user.id,
        entity_type="tenant",
        entity_id=ctx.tenant_id,
        before=before,
        after=changes,
        meta=meta,
    )
    ctx.db.commit()
    return ctx.tenant


@router.get("/current/settings", response_model=TenantSettingsOut)
def get_settings_(ctx: TenantContext = Depends(require(Perm.TENANT_READ))):
    return ctx.db.get(TenantSettings, ctx.tenant_id)


@router.patch("/current/settings", response_model=TenantSettingsOut)
def update_settings(
    data: TenantSettingsUpdate,
    ctx: TenantContext = Depends(require(Perm.ALERTS_CONFIGURE)),
    meta: RequestMeta = Depends(request_meta),
):
    st = ctx.db.get(TenantSettings, ctx.tenant_id)
    changes = data.model_dump(exclude_unset=True)
    up = changes.get("threshold_upcoming_days", st.threshold_upcoming_days)
    al = changes.get("threshold_alert_days", st.threshold_alert_days)
    cr = changes.get("threshold_critical_days", st.threshold_critical_days)
    if not (up > al > cr >= 0):
        raise AppError("Los umbrales deben cumplir: próximo > alerta > crítico ≥ 0", code="validation_error")
    before = {k: (str(getattr(st, k)) if k.startswith("send_window") else getattr(st, k)) for k in changes}
    for k, v in changes.items():
        setattr(st, k, v)
    audit_service.record(
        ctx.db,
        "tenant.settings_updated",
        tenant_id=ctx.tenant_id,
        user_id=ctx.user.id,
        entity_type="tenant_settings",
        entity_id=ctx.tenant_id,
        before=before,
        after={k: (str(v) if k.startswith("send_window") else v) for k, v in changes.items()},
        meta=meta,
    )
    ctx.db.commit()
    return st


@router.get("/current/subscription", response_model=SubscriptionOut)
def subscription(ctx: TenantContext = Depends(require(Perm.TENANT_READ))):
    return user_service.current_subscription(ctx.db, ctx.tenant_id)
