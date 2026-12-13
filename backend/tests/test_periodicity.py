from datetime import date

import pytest

from app.services.periodicity import add_months, next_due


def test_month_end_clamps_and_keeps_anchor():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)  # bisiesto
    assert add_months(date(2026, 1, 31), 2) == date(2026, 3, 31)
    # Desde 28-feb con ancla 31 vuelve al 31 de marzo
    assert add_months(date(2026, 2, 28), 1, anchor_day=31) == date(2026, 3, 31)


def test_year_rollover():
    assert add_months(date(2026, 11, 15), 3) == date(2027, 2, 15)
    assert add_months(date(2028, 2, 29), 12) == date(2029, 2, 28)


@pytest.mark.parametrize(
    ("periodicity", "expected"),
    [
        ("unica", None),
        ("semanal", date(2026, 3, 22)),
        ("mensual", date(2026, 4, 15)),
        ("bimestral", date(2026, 5, 15)),
        ("trimestral", date(2026, 6, 15)),
        ("semestral", date(2026, 9, 15)),
        ("anual", date(2027, 3, 15)),
        ("bienal", date(2028, 3, 15)),
    ],
)
def test_next_due(periodicity, expected):
    assert next_due(date(2026, 3, 15), periodicity) == expected


def test_custom_interval():
    assert next_due(date(2026, 3, 15), "personalizada", 45) == date(2026, 4, 29)
    with pytest.raises(ValueError):
        next_due(date(2026, 3, 15), "personalizada")
    with pytest.raises(ValueError):
        next_due(date(2026, 3, 15), "quincenal")
