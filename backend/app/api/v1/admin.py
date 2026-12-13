"""Panel SaaS mínimo para el superadministrador (se amplía en Fase 2)."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_superadmin
from app.core.db import get_db
from app.models import Plan, Tenant, User
from app.schemas.tenant import PlanOut

router = APIRouter(prefix="/admin", tags=["administración SaaS"])


class PlatformStats(BaseModel):
    tenants_total: int
    tenants_active: int
    users_total: int


@router.get("/stats", response_model=PlatformStats)
def stats(_: User = Depends(require_superadmin), db: Session = Depends(get_db)):
    """Indicadores globales sin acceder a datos operativos de los clientes."""
    return PlatformStats(
        tenants_total=db.scalar(select(func.count()).select_from(Tenant)),
        tenants_active=db.scalar(select(func.count()).select_from(Tenant).where(Tenant.status == "active")),
        users_total=db.scalar(select(func.count()).select_from(User)),
    )


@router.get("/plans", response_model=list[PlanOut])
def plans(_: User = Depends(require_superadmin), db: Session = Depends(get_db)):
    return db.scalars(select(Plan).order_by(Plan.sort_order)).all()
