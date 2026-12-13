import logging

from fastapi import APIRouter, BackgroundTasks, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import request_meta
from app.core.config import get_settings
from app.core.db import get_db
from app.integrations.email import send_email
from app.models import ContactRequest, Plan
from app.schemas.common import Message
from app.schemas.contact import ContactRequestIn
from app.schemas.tenant import PlanOut
from app.security.rate_limit import check_rate_limit
from app.services import audit_service, email_templates
from app.services.auth_service import PRIVACY_VERSION
from app.services.context import RequestMeta

logger = logging.getLogger("vence360.contact")

router = APIRouter(prefix="/public", tags=["público"])

CONTACT_OK = "Recibimos tu solicitud. Te escribiremos al correo indicado."


@router.get("/plans", response_model=list[PlanOut], summary="Planes vigentes para la landing")
def public_plans(db: Session = Depends(get_db)):
    return db.scalars(select(Plan).where(Plan.is_active.is_(True)).order_by(Plan.sort_order)).all()


@router.post(
    "/contact",
    response_model=Message,
    status_code=status.HTTP_201_CREATED,
    summary="Solicitud de demostración o contacto desde la landing",
)
def contact(
    data: ContactRequestIn,
    bg: BackgroundTasks,
    db: Session = Depends(get_db),
    meta: RequestMeta = Depends(request_meta),
):
    settings = get_settings()
    check_rate_limit(f"contact:{meta.ip}", settings.contact_rate_limit_per_hour, window_seconds=3600)
    if data.website:
        # Honeypot: respondemos igual para no dar pistas al bot, pero no guardamos nada.
        logger.info("contact honeypot triggered")
        return Message(message=CONTACT_OK)
    check_rate_limit(f"contact-email:{data.email.lower()}", 3, window_seconds=3600)
    req = ContactRequest(
        kind=data.kind,
        name=data.name,
        company=data.company,
        email=data.email.lower(),
        phone=data.phone,
        sector=data.sector,
        company_size=data.company_size,
        message=data.message,
        accept_privacy=True,
        privacy_version=PRIVACY_VERSION,
        status="nuevo",
        ip=meta.ip,
        user_agent=(meta.user_agent or "")[:300] or None,
    )
    db.add(req)
    db.flush()
    audit_service.record(
        db,
        "contact.request_created",
        tenant_id=None,
        user_id=None,
        entity_type="contact_request",
        entity_id=req.id,
        after={"kind": req.kind, "company": req.company},
        meta=meta,
    )
    db.commit()
    bg.add_task(send_email, email_templates.contact_ack(req.email, req.name, req.kind))
    if settings.sales_email:
        bg.add_task(send_email, email_templates.contact_sales(settings.sales_email, req))
    return Message(message=CONTACT_OK)
