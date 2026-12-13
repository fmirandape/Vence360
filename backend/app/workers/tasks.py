import logging
from datetime import UTC, datetime

from app.workers.celery_app import celery_app

logger = logging.getLogger("vence360.worker")


@celery_app.task(name="vence360.heartbeat")
def heartbeat() -> str:
    """Latido para verificar que worker y beat funcionan."""
    now = datetime.now(UTC).isoformat()
    logger.info("heartbeat", extra={"extra_fields": {"at": now}})
    return now


@celery_app.task(name="vence360.run_expiry_engine")
def run_expiry_engine() -> dict:
    """Recalcula estados y encola alertas de todas las organizaciones activas (idempotente)."""
    from app.services.notification_engine import run_engine

    r = run_engine()
    summary = {"tenants": r.tenants, "status_changes": r.status_changes, "queued": r.queued, "errors": len(r.errors)}
    logger.info("expiry_engine", extra={"extra_fields": summary})
    return summary


@celery_app.task(name="vence360.dispatch_notifications")
def dispatch_notifications() -> dict:
    """Entrega las notificaciones pendientes dentro del horario permitido."""
    from app.services.notification_engine import dispatch

    totals = dispatch()
    if any(totals.values()):
        logger.info("dispatch", extra={"extra_fields": totals})
    return totals
