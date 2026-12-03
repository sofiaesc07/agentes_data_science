from datetime import datetime, timedelta, timezone

from src.config import DISPLAY_TZ
from src.services import own_calendar as oc


def gt(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=DISPLAY_TZ).astimezone(timezone.utc)


def test_horario_habil():
    assert oc.is_business_slot(gt(2026, 12, 3, 9))           # jueves 09:00
    assert not oc.is_business_slot(gt(2026, 12, 5, 9))       # sábado
    assert not oc.is_business_slot(gt(2026, 12, 3, 12, 15))  # almuerzo
    assert not oc.is_business_slot(gt(2026, 12, 3, 16, 50))  # termina después de 17:00
    assert not oc.is_business_slot(gt(2026, 12, 3, 7, 45))


def test_find_slot_evita_traslapes_y_fin_de_semana():
    busy = [(gt(2026, 12, 4, 9), gt(2026, 12, 4, 9, 15))]
    assert oc.find_slot(gt(2026, 12, 4, 8, 50), busy) == gt(2026, 12, 4, 9, 15)
    assert oc.find_slot(gt(2026, 12, 5, 10), []) == gt(2026, 12, 7, 9)  # sábado → lunes 09:00
    assert oc.find_slot(gt(2026, 12, 4, 11, 50), []) == gt(2026, 12, 4, 13)  # salta almuerzo


def test_dias_habiles():
    assert oc.add_business_days(gt(2026, 12, 4, 10), 2) == gt(2026, 12, 8, 17)  # vie + 2 hábiles = mar


def test_create_event_reubica_si_hay_conflicto(c):
    with c.db.session() as s:
        a = oc.create_event(s, title="a", start_utc=gt(2026, 12, 9, 10), created_by="u")
        b = oc.create_event(s, title="b", start_utc=gt(2026, 12, 9, 10), created_by="u")
        assert b.start_utc == gt(2026, 12, 9, 10, 15)
        assert oc.find_conflicts(oc.scheduled_events(s)) == []


def test_conflictos_detectados(c):
    from src.models import CalendarEvent
    with c.db.session() as s:
        s.add(CalendarEvent(title="x", start_utc=gt(2026, 12, 9, 10), end_utc=gt(2026, 12, 9, 10, 30), created_by="u"))
        s.add(CalendarEvent(title="y", start_utc=gt(2026, 12, 9, 10, 15), end_utc=gt(2026, 12, 9, 10, 45), created_by="u"))
    with c.db.session() as s:
        assert len(oc.find_conflicts(oc.scheduled_events(s))) == 1
