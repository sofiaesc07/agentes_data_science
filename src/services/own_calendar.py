"""Calendario PROPIO del sistema (la propuesta descarta el calendario corporativo por permisos).

- Los eventos viven en SQLite (tabla calendar_events) y se exportan a ICS para importarlos
  manualmente en Google/Outlook si se desea.
- Búsqueda de horarios sin conflicto: días hábiles L–V, 08:00–17:00 hora de Guatemala,
  sin la hora de almuerzo (12:00–13:00), bloques de 15 min, sin traslapes con eventos programados.
- El calendario NO es fuente del estado de un pendiente: un evento «resuelto» solo refleja
  que una persona registró la respuesta en la aplicación.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone

from icalendar import Alarm, Calendar, Event
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.config import DISPLAY_TZ
from src.models import CalendarEvent, utcnow

SLOT = timedelta(minutes=15)
WORK_START, WORK_END = time(8, 0), time(17, 0)
LUNCH_START, LUNCH_END = time(12, 0), time(13, 0)
PREFERRED_START = time(9, 0)
UID_DOMAIN = "dsaw-agentes.local"


def _ceil_slot(dt: datetime) -> datetime:
    dt = dt.replace(second=0, microsecond=0)
    rem = dt.minute % 15
    return dt if rem == 0 else dt + timedelta(minutes=15 - rem)


def is_business_slot(start_utc: datetime, duration: timedelta = SLOT) -> bool:
    loc = start_utc.astimezone(DISPLAY_TZ)
    end = (start_utc + duration).astimezone(DISPLAY_TZ)
    if loc.weekday() >= 5 or loc.date() != end.date():
        return False
    if loc.time() < WORK_START or end.time() > WORK_END:
        return False
    if loc.time() < LUNCH_END and end.time() > LUNCH_START:
        return False
    return True


def overlaps(a_start, a_end, b_start, b_end) -> bool:
    return a_start < b_end and b_start < a_end


def find_slot(not_before_utc: datetime, busy: list[tuple[datetime, datetime]], duration: timedelta = SLOT,
              horizon_days: int = 60, preferred_start: time = PREFERRED_START) -> datetime:
    """Primer bloque hábil libre a partir de not_before (preferentemente desde las 09:00)."""
    loc = not_before_utc.astimezone(DISPLAY_TZ)
    for day_offset in range(horizon_days):
        day = (loc + timedelta(days=day_offset)).date()
        day_start = datetime.combine(day, preferred_start, tzinfo=DISPLAY_TZ)
        cand = max(_ceil_slot(not_before_utc).astimezone(DISPLAY_TZ), day_start) if day_offset == 0 else day_start
        end_of_day = datetime.combine(day, WORK_END, tzinfo=DISPLAY_TZ)
        while cand + duration <= end_of_day:
            c_utc = cand.astimezone(timezone.utc)
            if is_business_slot(c_utc, duration) and not any(overlaps(c_utc, c_utc + duration, s, e) for s, e in busy):
                return c_utc
            cand += SLOT
    raise RuntimeError("No hay horarios libres en el horizonte configurado")


def add_business_days(dt_utc: datetime, days: int, at: time = time(17, 0)) -> datetime:
    loc = dt_utc.astimezone(DISPLAY_TZ)
    d = loc.date()
    added = 0
    while added < days:
        d += timedelta(days=1)
        if d.weekday() < 5:
            added += 1
    return datetime.combine(d, at, tzinfo=DISPLAY_TZ).astimezone(timezone.utc)


def busy_intervals(s: Session) -> list[tuple[datetime, datetime]]:
    return [(e.start_utc, e.end_utc) for e in
            s.scalars(select(CalendarEvent).where(CalendarEvent.status == "programado"))]


def scheduled_events(s: Session, include_all: bool = False) -> list[CalendarEvent]:
    q = select(CalendarEvent).order_by(CalendarEvent.start_utc)
    if not include_all:
        q = q.where(CalendarEvent.status == "programado")
    return list(s.scalars(q))


def find_conflicts(events: list[CalendarEvent]) -> list[tuple[str, str]]:
    ev = sorted([e for e in events if e.status == "programado"], key=lambda e: e.start_utc)
    out = []
    for i, a in enumerate(ev):
        for b in ev[i + 1:]:
            if b.start_utc >= a.end_utc:
                break
            out.append((a.id, b.id))
    return out


def create_event(s: Session, *, title: str, start_utc: datetime, created_by: str, task_id: str | None = None,
                 request_id: str | None = None, description: str = "", kind: str = "recordatorio",
                 proposal_id: str | None = None, duration: timedelta = SLOT) -> CalendarEvent:
    """Crea un evento; si el horario ya está ocupado o no es hábil, toma el siguiente libre (nunca traslapa)."""
    busy = busy_intervals(s)
    if not is_business_slot(start_utc, duration) or any(overlaps(start_utc, start_utc + duration, a, b) for a, b in busy):
        start_utc = find_slot(start_utc, busy, duration)
    ev = CalendarEvent(title=title[:250], description=description, start_utc=start_utc, end_utc=start_utc + duration,
                       kind=kind, task_id=task_id, request_id=request_id, created_by=created_by,
                       proposal_id=proposal_id)
    s.add(ev)
    s.flush()
    return ev


def resolve_task_events(s: Session, task_id: str, status: str = "resuelto") -> int:
    n = 0
    for e in s.scalars(select(CalendarEvent).where(CalendarEvent.task_id == task_id,
                                                   CalendarEvent.status == "programado")):
        e.status = status
        e.sequence += 1
        n += 1
    return n


def build_calendar_ics(events: list[CalendarEvent]) -> bytes:
    cal = Calendar()
    cal.add("prodid", "-//DSAW Agentes//Calendario propio de seguimiento//ES")
    cal.add("version", "2.0")
    cal.add("method", "PUBLISH")
    cal.add("x-wr-calname", "Seguimiento de requerimientos")
    for e in events:
        ev = Event()
        ev.add("uid", f"{e.id}@{UID_DOMAIN}")
        ev.add("dtstamp", utcnow())
        ev.add("dtstart", e.start_utc.replace(microsecond=0))
        ev.add("dtend", e.end_utc.replace(microsecond=0))
        ev.add("summary", e.title)
        ev.add("description", (e.description or "") +
               "\n\nRecordatorio del calendario propio del sistema. Modificarlo fuera de la app no cambia el pendiente.")
        ev.add("sequence", e.sequence)
        ev.add("status", "CONFIRMED" if e.status == "programado" else "CANCELLED")
        if e.status == "programado":
            al = Alarm()
            al.add("action", "DISPLAY")
            al.add("description", e.title)
            al.add("trigger", timedelta(minutes=-15))
            ev.add_component(al)
        cal.add_component(ev)
    return cal.to_ical()
