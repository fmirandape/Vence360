"""Cálculo de la siguiente fecha según la periodicidad (ADR-003).

Reglas:
* Los meses se suman sobre el día "ancla" (el día original). Si el mes destino es más corto,
  se usa su último día: 31-ene + 1 mes = 28-feb (29 en bisiesto); 31-ene + 2 meses = 31-mar.
* No se mueven fechas por fines de semana ni festivos.
"""

import calendar
from datetime import date, timedelta

MONTHS = {"mensual": 1, "bimestral": 2, "trimestral": 3, "semestral": 6, "anual": 12, "bienal": 24}


def add_months(d: date, months: int, anchor_day: int | None = None) -> date:
    anchor = anchor_day or d.day
    total = d.month - 1 + months
    year, month = d.year + total // 12, total % 12 + 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(anchor, last))


def next_due(
    due: date, periodicity: str, custom_interval_days: int | None = None, anchor_day: int | None = None
) -> date | None:
    """Siguiente vencimiento después de `due`; None si la obligación es única."""
    if periodicity == "unica":
        return None
    if periodicity == "semanal":
        return due + timedelta(days=7)
    if periodicity == "personalizada":
        if not custom_interval_days:
            raise ValueError("La periodicidad personalizada requiere un intervalo en días")
        return due + timedelta(days=custom_interval_days)
    if periodicity in MONTHS:
        return add_months(due, MONTHS[periodicity], anchor_day)
    raise ValueError(f"Periodicidad desconocida: {periodicity}")
