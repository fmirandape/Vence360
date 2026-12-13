"""Cálculo de estado de vencimiento (núcleo del motor; ver ADR-003).

Las fechas son días calendario. "Hoy" se evalúa en la zona horaria de la organización.
La programación diaria y las periodicidades se completan en la etapa 4.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Thresholds:
    upcoming: int = 30
    alert: int = 15
    critical: int = 7


def today_in(tz_name: str, now: datetime | None = None) -> date:
    now = now or datetime.now(UTC)
    return now.astimezone(ZoneInfo(tz_name)).date()


def days_remaining(due: date, today: date) -> int:
    return (due - today).days


def compute_status(due: date, today: date, lifecycle: str, t: Thresholds) -> str:
    """Vigente > próximo (≤ upcoming) > alerta (≤ alert) > crítico (≤ critical, incluye el día 0) > vencido (< 0)."""
    if lifecycle != "activa":
        return "inactivo"
    d = days_remaining(due, today)
    if d < 0:
        return "vencido"
    if d <= t.critical:
        return "critico"
    if d <= t.alert:
        return "alerta"
    if d <= t.upcoming:
        return "proximo"
    return "vigente"
