"""Aplicación Celery: latido, motor de vencimientos (cada hora) y entrega de alertas (cada minuto).

El motor es idempotente, así que correrlo cada hora garantiza que un día perdido se recupere
sin duplicar avisos.
"""

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

_s = get_settings()

celery_app = Celery("vence360", broker=_s.redis_url, backend=_s.redis_url, include=["app.workers.tasks"])
celery_app.conf.update(
    timezone="America/Bogota",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "heartbeat": {"task": "vence360.heartbeat", "schedule": 300.0},
        "expiry-engine": {"task": "vence360.run_expiry_engine", "schedule": crontab(minute=5)},
        "dispatch-notifications": {"task": "vence360.dispatch_notifications", "schedule": 60.0},
    },
)
