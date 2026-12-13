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
