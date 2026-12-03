"""Exportación ICS (RFC 5545). Modo de calendario obligatorio: funciona sin credenciales.

Política: el evento es una PROYECCIÓN de la fecha límite. Importarlo en Google/Outlook no
sincroniza nada y los cambios hechos en el calendario no modifican el estado de la tarea.
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from icalendar import Alarm, Calendar, Event

from src.config import BASE_DIR
from src.models import Task, utcnow

UID_DOMAIN = "dsaw-agentes.local"
EVENT_DURATION = timedelta(minutes=30)
EXPORT_DIR = BASE_DIR / "data" / "exports"


class MissingDueDateError(ValueError):
    pass


def event_uid(task_id: str) -> str:
    return f"{task_id}@{UID_DOMAIN}"


def build_ics(task: Task) -> bytes:
    if task.due_at_utc is None:
        raise MissingDueDateError("La tarea no tiene fecha límite: no se puede crear el evento (no se inventa una).")
    cal = Calendar()
    cal.add("prodid", "-//DSAW Agentes//Seguimiento de tareas//ES")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("method", "PUBLISH")
    ev = Event()
    ev.add("uid", event_uid(task.id))
    ev.add("dtstamp", utcnow())
    # Bloque de 30 min que termina en la fecha límite. Horas en UTC (sufijo Z).
    due = task.due_at_utc.replace(microsecond=0)
    ev.add("dtstart", due - EVENT_DURATION)
    ev.add("dtend", due)
    ev.add("summary", f"[Tarea] {task.title}")
    ev.add("description",
           f"Responsable: {task.owner or 'SIN RESPONSABLE'}\nPrioridad: {task.priority}\n"
           f"Estado registrado al exportar: {task.status} (rev. {task.revision})\nID tarea: {task.id}\n\n"
           "Este evento es solo un recordatorio de la fecha límite. El estado real se consulta en la aplicación; "
           "modificar o borrar este evento NO cambia la tarea.")
    ev.add("sequence", task.revision)
    ev.add("status", "CANCELLED" if task.status == "cancelada" else "CONFIRMED")
    alarm = Alarm()
    alarm.add("action", "DISPLAY")
    alarm.add("description", f"Vence: {task.title}")
    alarm.add("trigger", timedelta(hours=-1))
    ev.add_component(alarm)
    cal.add_component(ev)
    return cal.to_ical()


def write_ics(task: Task, directory: Path | None = None) -> Path:
    directory = directory or EXPORT_DIR
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"tarea_{task.id}.ics"
    path.write_bytes(build_ics(task))
    return path
