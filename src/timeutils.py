"""Zona horaria: interno UTC, visualización America/Guatemala."""
from __future__ import annotations

from datetime import date, datetime, time, timezone

from src.config import DISPLAY_TZ


def to_local(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        raise ValueError("datetime naive no permitido")
    return dt.astimezone(DISPLAY_TZ)


def fmt_local(dt: datetime | None, with_tz: bool = True) -> str:
    loc = to_local(dt)
    if loc is None:
        return "—"
    return loc.strftime("%d/%m/%Y %H:%M") + (" (GT)" if with_tz else "")


def local_to_utc(d: date, t: time) -> datetime:
    return datetime.combine(d, t, tzinfo=DISPLAY_TZ).astimezone(timezone.utc)


def end_of_local_day_utc(d: date) -> datetime:
    """Regla documentada: una fecha sin hora vence a las 23:59 hora de Guatemala de ese día."""
    return local_to_utc(d, time(23, 59))


def local_date(dt: datetime) -> date:
    return to_local(dt).date()
