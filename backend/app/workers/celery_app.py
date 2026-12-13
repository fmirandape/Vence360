"""Aplicación Celery. El motor de vencimientos y las alertas se agregan en la etapa 4."""

from celery import Celery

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
    },
)
