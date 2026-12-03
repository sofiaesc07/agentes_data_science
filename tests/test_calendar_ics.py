from datetime import timedelta

import pytest
from icalendar import Calendar

from src.repositories.tasks import TaskRepository
from src.services.calendar_ics import MissingDueDateError, build_ics, event_uid


def test_09_exportar_ics_y_parsear(c, make_task):
    t = make_task(title="Entregar conciliación bancaria", due_in_hours=30)
    cal = Calendar.from_ical(build_ics(t))
    ev = cal.walk("VEVENT")[0]
    assert str(ev["UID"]) == f"{t.id}@dsaw-agentes.local" == event_uid(t.id)
    assert str(ev["SUMMARY"]) == "[Tarea] Entregar conciliación bancaria"
    due = t.due_at_utc.replace(microsecond=0)
    assert ev.decoded("DTEND") == due
    assert ev.decoded("DTSTART") == due - timedelta(minutes=30)
    assert ev.decoded("DTEND").utcoffset() == timedelta(0)
    assert "NO cambia la tarea" in str(ev["DESCRIPTION"]).replace("\n", " ")
    assert cal.walk("VALARM")


def test_ics_uid_estable_entre_exportaciones(c, make_task):
    t = make_task()
    a = Calendar.from_ical(build_ics(t)).walk("VEVENT")[0]
    b = Calendar.from_ical(build_ics(t)).walk("VEVENT")[0]
    assert str(a["UID"]) == str(b["UID"])


def test_ics_sin_fecha_no_inventa(c, make_task):
    t = make_task(due_in_hours=None)
    with pytest.raises(MissingDueDateError):
        build_ics(t)


def test_ics_calendario_propio(c, make_request):
    from src.services import own_calendar
    r = make_request("SOL-03")
    res = c.orchestrator.process_request(r.id, "coord")
    c.approvals.approve(res.proposal_ids[0], "coord")
    with c.db.session() as s:
        evs = own_calendar.scheduled_events(s)
    cal = Calendar.from_ical(own_calendar.build_calendar_ics(evs))
    vevents = cal.walk("VEVENT")
    assert len(vevents) == len(evs) > 0
    assert {str(v["UID"]) for v in vevents} == {f"{e.id}@dsaw-agentes.local" for e in evs}
    assert all(v.decoded("DTSTART").utcoffset() == timedelta(0) for v in vevents)
