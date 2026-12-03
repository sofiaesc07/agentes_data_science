"""Estadísticas calculadas SOLO a partir de la base de datos (dashboard y reportes). Nada simulado."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import timedelta

from sqlalchemy import select

from src.db import Database
from src.models import (TASK_STATUSES, TERMINAL_STATUSES, AgentRun, CalendarEvent, Request, SpecVersion, Task,
                        TaskStatusHistory, utcnow)
from src.services import own_calendar
from src.timeutils import local_date, to_local

AGENTS = ("agente_1_interpretacion", "agente_2_validacion", "agente_3_especificacion", "agente_4_seguimiento")


class ReportsService:
    def __init__(self, db: Database):
        self.db = db

    def dashboard(self) -> dict:
        now = utcnow()
        with self.db.session() as s:
            reqs = list(s.scalars(select(Request)))
            tasks = list(s.scalars(select(Task)))
            hist = list(s.scalars(select(TaskStatusHistory).where(
                TaskStatusHistory.changed_at_utc >= now - timedelta(days=14))))
            specs = list(s.scalars(select(SpecVersion)))
            events = own_calendar.scheduled_events(s)
        open_t = [t for t in tasks if t.status not in TERMINAL_STATUSES]
        overdue = [t for t in open_t if t.due_at_utc and t.due_at_utc < now]
        upcoming = sorted([t for t in open_t if t.due_at_utc and t.due_at_utc >= now], key=lambda t: t.due_at_utc)[:8]
        by_status = Counter(t.status for t in tasks)
        # actividad por día (cambios de estado registrados) — últimos 14 días, hora de Guatemala
        days = [(now - timedelta(days=i)) for i in range(13, -1, -1)]
        per_day = Counter(local_date(h.changed_at_utc).isoformat() for h in hist if h.old_status is not None)
        completed_day = Counter(local_date(h.changed_at_utc).isoformat() for h in hist if h.new_status == "completada")
        latest_cov = {}
        for sv in specs:
            if sv.request_id not in latest_cov or sv.version > latest_cov[sv.request_id][0]:
                latest_cov[sv.request_id] = (sv.version, sv.coverage_pct)
        titles = {r.id: (r.case_id or r.title or r.id[:8]) for r in reqs}
        return {
            "projects_active": sum(r.status not in ("aprobada", "cancelada") for r in reqs),
            "projects_total": len(reqs),
            "projects_by_status": dict(Counter(r.status for r in reqs)),
            "tasks_pending": by_status.get("pendiente", 0),
            "tasks_in_progress": by_status.get("en_progreso", 0) + by_status.get("en_revision", 0),
            "tasks_completed": by_status.get("completada", 0),
            "tasks_blocked": by_status.get("bloqueada", 0),
            "tasks_overdue": len(overdue),
            "tasks_by_status": [{"status": st, "count": by_status.get(st, 0)} for st in TASK_STATUSES],
            "upcoming": [{"id": t.id, "title": t.title, "due_at_utc": t.due_at_utc.isoformat(), "status": t.status,
                          "owner": t.owner, "project": titles.get(t.request_id)} for t in upcoming],
            "overdue": [{"id": t.id, "title": t.title, "due_at_utc": t.due_at_utc.isoformat(), "status": t.status,
                         "owner": t.owner, "project": titles.get(t.request_id)} for t in
                        sorted(overdue, key=lambda t: t.due_at_utc)[:8]],
            "activity_by_day": [{"day": local_date(d).isoformat(), "changes": per_day.get(local_date(d).isoformat(), 0),
                                 "completed": completed_day.get(local_date(d).isoformat(), 0)} for d in days],
            "coverage_by_project": [{"project": titles.get(rid, rid[:8]), "version": v, "coverage": c}
                                    for rid, (v, c) in latest_cov.items()],
            "reminders_scheduled": len(events),
            "calendar_conflicts": len(own_calendar.find_conflicts(events)),
        }

    def activity(self, limit: int = 20) -> list[dict]:
        with self.db.session() as s:
            hist = list(s.scalars(select(TaskStatusHistory).order_by(TaskStatusHistory.changed_at_utc.desc()).limit(limit)))
            titles = {t.id: t.title for t in s.scalars(select(Task).where(Task.id.in_([h.task_id for h in hist])))}
        return [{"task_id": h.task_id, "task": titles.get(h.task_id, ""), "from": h.old_status, "to": h.new_status,
                 "by": h.changed_by, "at": h.changed_at_utc.isoformat(), "source": h.source, "reason": h.reason}
                for h in hist]

    def reports(self) -> dict:
        now = utcnow()
        with self.db.session() as s:
            tasks = list(s.scalars(select(Task)))
            runs = list(s.scalars(select(AgentRun)))
            hist = list(s.scalars(select(TaskStatusHistory).where(TaskStatusHistory.new_status == "completada")))
        completed_at = {}
        for h in hist:
            completed_at[h.task_id] = max(completed_at.get(h.task_id, h.changed_at_utc), h.changed_at_utc)
        on_time = late = 0
        for t in tasks:
            if t.status == "completada" and t.due_at_utc and t.id in completed_at:
                if completed_at[t.id] <= t.due_at_utc:
                    on_time += 1
                else:
                    late += 1
        by_kind = defaultdict(Counter)
        for t in tasks:
            by_kind[t.kind][t.status] += 1
        agent_out = defaultdict(Counter)
        for r in runs:
            if r.agent_name in AGENTS:
                agent_out[r.agent_name][r.outcome] += 1
        open_t = [t for t in tasks if t.status not in TERMINAL_STATUSES]
        return {
            "tasks_total": len(tasks),
            "compliance": {"on_time": on_time, "late": late,
                           "pct_on_time": round(100 * on_time / (on_time + late), 1) if (on_time + late) else None},
            "open_overdue": sum(1 for t in open_t if t.due_at_utc and t.due_at_utc < now),
            "open_no_owner": sum(1 for t in open_t if not t.owner),
            "open_no_due": sum(1 for t in open_t if not t.due_at_utc),
            "by_kind": [{"kind": k, **{st: c.get(st, 0) for st in TASK_STATUSES}} for k, c in by_kind.items()],
            "agent_outcomes": [{"agent": a, "ok": agent_out[a].get("ok", 0),
                                "info_incompleta": agent_out[a].get("info_incompleta", 0),
                                "denegado": agent_out[a].get("denegado", 0), "error": agent_out[a].get("error", 0),
                                "escalado": agent_out[a].get("escalado", 0)} for a in AGENTS],
            "runs_total": len(runs),
        }
