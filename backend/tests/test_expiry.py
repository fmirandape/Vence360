from datetime import UTC, date, datetime

from app.services.expiry import Thresholds, compute_status, today_in

T = Thresholds()
TODAY = date(2027, 3, 18)


def status(days: int, lifecycle: str = "activa", t: Thresholds = T) -> str:
    return compute_status(date.fromordinal(TODAY.toordinal() + days), TODAY, lifecycle, t)


def test_default_thresholds_boundaries():
    assert status(31) == "vigente"
    assert status(30) == "proximo"
    assert status(16) == "proximo"
    assert status(15) == "alerta"
    assert status(8) == "alerta"
    assert status(7) == "critico"
    assert status(0) == "critico"
    assert status(-1) == "vencido"


def test_inactive_lifecycles():
    assert status(-10, "archivada") == "inactivo"
    assert status(100, "cancelada") == "inactivo"


def test_custom_thresholds():
    t = Thresholds(upcoming=60, alert=20, critical=3)
    assert status(45, t=t) == "proximo"
    assert status(4, t=t) == "alerta"
    assert status(3, t=t) == "critico"


def test_today_uses_tenant_timezone():
    # 2027-01-01 03:00 UTC es todavía 31 de diciembre en Bogotá (UTC-5)
    now = datetime(2027, 1, 1, 3, 0, tzinfo=UTC)
    assert today_in("America/Bogota", now) == date(2026, 12, 31)
    assert today_in("Europe/Madrid", now) == date(2027, 1, 1)


def test_leap_year_day_counts():
    assert compute_status(date(2028, 2, 29), date(2028, 2, 28), "activa", T) == "critico"
    assert (date(2028, 3, 1) - date(2028, 2, 28)).days == 2
