"""Reglas deterministas de seguimiento (usadas por el Agente 4).

Fuente de verdad: SQLite (tareas, historial de estados, comentarios, enlaces de calendario).
Nunca se deduce un estado: vencida es una propiedad calculada; el calendario no informa estado.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.config import Settings
from src.models import TERMINAL_STATUSES, Task, TaskComment, TaskStatusHistory
from src.repositories.tasks import TaskRepository
from src.schemas import Finding
from src.timeutils import fmt_local


@dataclass
class TrackingReport:
    checked_at: datetime
    tasks_checked: int
    findings: list[Finding]

    def by_kind(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for f in self.findings:
            out[f.kind] = out.get(f.kind, 0) + 1
        return out


def last_activity(s: Session, task: Task) -> datetime:
    h = s.scalar(select(func.max(TaskStatusHistory.changed_at_utc)).where(TaskStatusHistory.task_id == task.id))
    c = s.scalar(select(func.max(TaskComment.created_at_utc)).where(TaskComment.task_id == task.id))
    candidates = [task.updated_at_utc]
    for v in (h, c):
        if v is not None:
            candidates.append(v if v.tzinfo else v.replace(tzinfo=timezone.utc))
    return max(candidates)


def evaluate(s: Session, now: datetime, settings: Settings) -> TrackingReport:
    repo = TaskRepository(s)
    tasks = repo.list(include_terminal=False)
    links = {}
    for l in repo.calendar_links():
        links.setdefault(l.task_id, []).append(l)
    findings: list[Finding] = []
    from src.services import own_calendar
    events = own_calendar.scheduled_events(s)
    has_future_reminder = {e.task_id for e in events if e.end_utc > now}

    def add(t: Task, kind: str, sev: str, msg: str, rec: str) -> None:
        findings.append(Finding(task_id=t.id, title=t.title, kind=kind, severity=sev, message=msg,
                                recommendation=rec, status=t.status, owner=t.owner, due_at_utc=t.due_at_utc))

    for t in tasks:
        assert t.status not in TERMINAL_STATUSES
        missing = [n for n, v in (("responsable", t.owner), ("fecha límite", t.due_at_utc)) if not v]
        if missing:
            add(t, "informacion_incompleta", "alta" if "responsable" in missing else "media",
                f"Falta: {', '.join(missing)}. No se asigna ni se inventa ningún valor.",
                "Pedir a la persona coordinadora que complete los datos en la pantalla de Tareas.")
        if t.due_at_utc is not None:
            if t.due_at_utc < now and t.kind == "pregunta":
                hours = (now - t.due_at_utc).total_seconds() / 3600
                add(t, "vencida", "alta",
                    f"Plazo de respuesta vencido el {fmt_local(t.due_at_utc)} (hace {hours:.0f} h); no hay respuesta "
                    f"registrada. Estado registrado: «{t.status}». No se cambia automáticamente.",
                    f"Reprogramar el recordatorio y volver a contactar a {t.owner or 'la persona solicitante'} "
                    "(requiere aprobación).")
            elif t.due_at_utc < now:
                hours = (now - t.due_at_utc).total_seconds() / 3600
                add(t, "vencida", "alta",
                    f"Venció el {fmt_local(t.due_at_utc)} (hace {hours:.0f} h). Estado registrado: «{t.status}». "
                    "El estado NO se cambia automáticamente.",
                    f"Solicitar a {t.owner or 'la persona coordinadora'} que confirme el estado real o reprograme.")
            elif t.due_at_utc - now <= timedelta(hours=settings.due_soon_hours):
                add(t, "por_vencer", "media", f"Vence el {fmt_local(t.due_at_utc)}.",
                    "Proponer recordatorio en calendario (requiere aprobación).")
        if t.status == "bloqueada":
            add(t, "bloqueada", "media", "La tarea está registrada como bloqueada.",
                "Revisar el motivo del bloqueo en el historial y escalar a quien pueda destrabarla.")
        act = last_activity(s, t)
        if now - act > timedelta(days=settings.stale_days):
            add(t, "sin_actualizacion", "baja",
                f"Estado registrado «{t.status}» sin confirmación desde {fmt_local(act)}. "
                "No se asume avance ni finalización.",
                f"Solicitar actualización de estado a {t.owner or 'la persona coordinadora'}.")
        for l in links.get(t.id, []):
            if l.sync_status in {"error", "eliminado_externamente", "limite_tasa", "requiere_reconexion"}:
                add(t, "calendario_desactualizado", "media",
                    f"Calendario {l.provider}: estado de sincronización «{l.sync_status}». {l.last_error or ''}".strip(),
                    "Revisar en la pantalla Calendario y reintentar o reconciliar manualmente.")
            elif l.last_synced_revision is not None and l.last_synced_revision < t.revision and t.due_at_utc:
                add(t, "calendario_desactualizado", "baja",
                    f"La tarea cambió (rev. {t.revision}) después de la última publicación en {l.provider} "
                    f"(rev. {l.last_synced_revision}).",
                    "Proponer actualización del evento de calendario.")
        if t.request_id and t.id not in has_future_reminder:
            add(t, "sin_recordatorio", "media",
                "El pendiente no tiene un recordatorio futuro en el calendario propio.",
                "Proponer un recordatorio en un horario hábil libre (requiere aprobación).")
    by_id = {t.id: t for t in tasks}
    for a, b in own_calendar.find_conflicts(events):
        ea = next(e for e in events if e.id == a)
        t = by_id.get(ea.task_id)
        if t:
            add(t, "conflicto_calendario", "alta", f"El recordatorio del {fmt_local(ea.start_utc)} se traslapa con otro evento.",
                "Reprogramar uno de los recordatorios.")
    return TrackingReport(checked_at=now, tasks_checked=len(tasks), findings=findings)
