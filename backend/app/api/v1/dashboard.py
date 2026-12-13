"""Tablero, calendario y renovaciones de la organización."""

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query

from app.api.deps import TenantContext, require
from app.schemas.dashboard import CalendarItem, Dashboard
from app.schemas.renewal import RenewalPage
from app.security.rbac import Perm
from app.services import dashboard_service, renewal_service
from app.services.obligation_service import Ctx

router = APIRouter(tags=["tablero y calendario"])


def _ctx(tc: TenantContext) -> Ctx:
    return Ctx(tc.db, tc.tenant, tc.user.id)


@router.get("/dashboard", response_model=Dashboard)
def dashboard(tc: TenantContext = Depends(require(Perm.REPORTS_READ))):
    return dashboard_service.dashboard(_ctx(tc))


@router.get("/calendar", response_model=list[CalendarItem])
def calendar(
    start: date,
    end: date,
    category_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
    mine: bool = False,
    tc: TenantContext = Depends(require(Perm.OBLIGATIONS_READ)),
):
    """Vencimientos de obligaciones activas entre dos fechas (máximo 120 días)."""
    return dashboard_service.calendar(_ctx(tc), start, end, category_id, owner_id, mine)


@router.get("/renewals", response_model=RenewalPage)
def renewals(
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    tc: TenantContext = Depends(require(Perm.OBLIGATIONS_READ)),
):
    items, total, cost = renewal_service.list_all(_ctx(tc), date_from, date_to, page, page_size)
    return RenewalPage(items=items, total=total, page=page, page_size=page_size, total_cost_cop=cost)
