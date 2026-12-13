from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import Plan
from app.schemas.tenant import PlanOut

router = APIRouter(prefix="/public", tags=["público"])


@router.get("/plans", response_model=list[PlanOut], summary="Planes vigentes para la landing")
def public_plans(db: Session = Depends(get_db)):
    return db.scalars(select(Plan).where(Plan.is_active.is_(True)).order_by(Plan.sort_order)).all()
