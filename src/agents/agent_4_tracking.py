"""AGENTE 4 — Seguimiento (según la propuesta, reforzado con la retroalimentación docente).

Recibe los pendientes establecidos por los agentes anteriores (preguntas del Agente 2 y campos
pendientes de la ficha del Agente 3) y planifica alertas y recordatorios dinámicos en el
CALENDARIO PROPIO del sistema, sin conflictos de horario.

¿Cómo se entera del estado? Solo leyendo SQLite: el estado de cada pendiente lo cambia una
persona en la app (registrar ronda enviada → en_progreso; registrar respuesta → completada;
aprobar ficha → revisión completada). Nunca lo deduce de fechas, del calendario ni de silencios.

¿Cómo hace seguimiento? (a) al procesar una solicitud, «planificar_seguimiento» propone los
pendientes con su recordatorio; (b) «revisar_seguimiento» (botón o ejecución programada) aplica
reglas deterministas y propone reprogramar recordatorios vencidos o crear los que falten.
Todo lo que el agente produce son PROPUESTAS que una persona aprueba.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta

from sqlalchemy import select

from src.agents.base import AgentContext, BaseAgent
from src.agents.llm_adapter import LLMError
from src.models import CalendarEvent, Request, TERMINAL_STATUSES, Task
from src.repositories.tasks import NotFoundError, TaskRepository
from src.services import own_calendar, tracking_service
from src.timeutils import fmt_local


def answer_due(received_utc: datetime, deadline_iso: str | None, now: datetime) -> datetime:
    """Plazo para que el solicitante responda: 2 días hábiles desde la recepción (o desde ahora si ya pasó),
    sin exceder la víspera hábil de la fecha límite del requerimiento."""
    base = max(received_utc, now)
    due = own_calendar.add_business_days(base, 2)
    if deadline_iso:
        from datetime import date
        from src.timeutils import end_of_local_day_utc
        try:
            dl = end_of_local_day_utc(date.fromisoformat(deadline_iso)) - timedelta(days=1)
            if now + timedelta(hours=4) < dl < due:
                due = dl
        except ValueError:
            pass
    return due


class TrackingAgent(BaseAgent):
    name = "agente_4_seguimiento"
    display_name = "Agente 4 — Seguimiento"
    system_prompt = (
        "Eres el Agente 4 de seguimiento. Recibes hallazgos calculados por reglas deterministas a partir de la base "
        "de datos. Redacta un resumen breve en español. No agregues pendientes, estados, fechas ni responsables que no "
        "estén en los hallazgos. No afirmes que algo está resuelto. No cambies nada."
    )

    def run(self, action: str, payload: dict, ctx: AgentContext) -> dict:
        if action == "planificar_seguimiento":
            return self._plan(payload, ctx)
        if action == "revisar_seguimiento":
            return self._review(ctx)
        if action == "consultar_estado":
            return self._status(payload, ctx)
        raise ValueError(action)

    # ------------------------------------------------------------------ planificar
    def _plan(self, payload: dict, ctx: AgentContext) -> dict:
        for tool in ("sqlite.tasks.read", "calendario_propio.read", "buscador_horarios"):
            self.use_tool(ctx, tool)
        request_id = payload["request_id"]
        questions = payload.get("preguntas", [])
        deadline = payload.get("fecha_limite")
        with ctx.db.session() as s:
            req = s.get(Request, request_id)
            if req is None:
                raise NotFoundError(request_id)
            open_tasks = list(s.scalars(select(Task).where(Task.request_id == request_id,
                                                           Task.status.not_in(TERMINAL_STATUSES))))
            busy = own_calendar.busy_intervals(s)
            received = req.received_at_utc
            requester = req.requester or None
        open_fields = {t.field_key for t in open_tasks if t.kind == "pregunta"}
        has_review = any(t.kind == "revision_ficha" for t in open_tasks)
        items = []
        due = answer_due(received, deadline, ctx.now)
        for q in questions:
            if q["campo"] in open_fields:
                continue  # ya hay un pendiente abierto para ese campo: no se duplica
            # Recordatorio para dar seguimiento la víspera del plazo (primer bloque hábil libre desde las 09:00).
            slot = own_calendar.find_slot(max(ctx.now, due - timedelta(days=1)), busy)
            busy.append((slot, slot + own_calendar.SLOT))
            items.append({"kind": "pregunta", "field_key": q["campo"], "title": f"Pregunta: {q['pregunta'][:150]}",
                          "description": f"{q['pregunta']}\nMotivo: {q['motivo']}", "owner": requester,
                          "due_at_utc": due.isoformat(), "reminder_utc": slot.isoformat(),
                          "critica": q.get("critica", True)})
        if not has_review:
            review_due = own_calendar.add_business_days(due, 1)
            slot = own_calendar.find_slot(max(ctx.now, due), busy)
            busy.append((slot, slot + own_calendar.SLOT))
            items.append({"kind": "revision_ficha", "field_key": None, "title": "Revisar y aprobar la ficha técnica",
                          "description": "Revisar, corregir y aprobar la ficha (nada se cierra sin aprobación humana).",
                          "owner": None, "due_at_utc": review_due.isoformat(), "reminder_utc": slot.isoformat(),
                          "critica": True})
        proposals = []
        if items:
            proposals.append({
                "action_type": "registrar_pendientes", "task_id": None,
                "payload": {"request_id": request_id, "items": items},
                "rationale": f"{len(items)} pendientes con recordatorio en horario hábil libre (sin traslapes).",
                "dedupe_key": f"a4:plan:{request_id}:{payload.get('spec_version')}",
            })
        return {"items": items, "proposals": proposals}

    # ------------------------------------------------------------------ revisar
    def _review(self, ctx: AgentContext) -> dict:
        for tool in ("sqlite.tasks.read", "sqlite.history.read", "calendario_propio.read", "reglas_vencimiento"):
            self.use_tool(ctx, tool)
        with ctx.db.session() as s:
            report = tracking_service.evaluate(s, ctx.now, ctx.settings)
            open_tasks = {t.id: t for t in TaskRepository(s).list(include_terminal=False)}
            events = own_calendar.scheduled_events(s)
            busy = own_calendar.busy_intervals(s)
        future_event = {e.task_id for e in events if e.end_utc > ctx.now}
        proposals = []
        for f in report.findings:
            t = open_tasks.get(f.task_id)
            rev = t.revision if t else None
            if f.kind == "vencida" and t is not None and t.kind == "pregunta":
                slot = own_calendar.find_slot(ctx.now, busy)
                busy.append((slot, slot + own_calendar.SLOT))
                new_due = own_calendar.add_business_days(ctx.now, 1)
                proposals.append({"action_type": "reprogramar_recordatorio", "task_id": f.task_id,
                                  "payload": {"reminder_utc": slot.isoformat(), "new_due_utc": new_due.isoformat(),
                                              "motivo": f.message},
                                  "rationale": "Sin respuesta registrada al vencer el plazo: nuevo recordatorio y "
                                               "plazo de 1 día hábil.",
                                  "dedupe_key": f"a4:repro:{f.task_id}:{rev}"})
            elif f.kind in ("vencida", "sin_actualizacion"):
                proposals.append({"action_type": "solicitar_actualizacion_estado", "task_id": f.task_id,
                                  "payload": {"motivo": f.message, "dirigido_a": f.owner},
                                  "rationale": f.recommendation, "dedupe_key": f"a4:upd:{f.task_id}:{rev}:{f.kind}"})
            elif f.kind == "informacion_incompleta" and (t is None or t.kind == "accion"):
                proposals.append({"action_type": "solicitar_informacion", "task_id": f.task_id,
                                  "payload": {"faltantes": f.message}, "rationale": f.recommendation,
                                  "dedupe_key": f"a4:info:{f.task_id}:{rev}"})
            elif f.kind == "sin_recordatorio" and f.task_id not in future_event:
                start = ctx.now
                if t is not None and t.due_at_utc:
                    start = max(ctx.now, t.due_at_utc - timedelta(days=1))
                slot = own_calendar.find_slot(start, busy)
                busy.append((slot, slot + own_calendar.SLOT))
                proposals.append({"action_type": "programar_recordatorio", "task_id": f.task_id,
                                  "payload": {"reminder_utc": slot.isoformat()}, "rationale": f.recommendation,
                                  "dedupe_key": f"a4:rec:{f.task_id}:{rev}"})
        summary = self._summary(report, ctx)
        return {
            "checked_at": report.checked_at.isoformat(), "tasks_checked": report.tasks_checked,
            "findings": [f.model_dump(mode="json") for f in report.findings], "by_kind": report.by_kind(),
            "proposals": proposals, "summary": summary["text"], "summary_mode": summary["mode"],
            "checked_task_ids": list(open_tasks),
        }

    def _summary(self, report, ctx: AgentContext) -> dict:
        counts = report.by_kind()
        base = (f"Revisión del {fmt_local(report.checked_at)}: {report.tasks_checked} pendientes abiertos revisados. "
                + (", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in sorted(counts.items())) or "Sin hallazgos.")
                + " Ningún estado fue modificado por el agente.")
        if ctx.llm.available and report.findings:
            self.use_tool(ctx, "llm_resumen")
            try:
                facts = [{"titulo": f.title, "tipo": f.kind, "estado": f.status, "responsable": f.owner,
                          "detalle": f.message} for f in report.findings[:40]]
                txt = ctx.llm.complete(self.system_prompt, json.dumps(facts, ensure_ascii=False), max_tokens=500)
                if txt:
                    return {"text": base + "\n\nResumen LLM (no altera datos): " + txt.strip(), "mode": "llm"}
            except LLMError:
                pass
        return {"text": base, "mode": "plantilla"}

    # ------------------------------------------------------------------ consultar
    def _status(self, payload: dict, ctx: AgentContext) -> dict:
        self.use_tool(ctx, "sqlite.tasks.read")
        self.use_tool(ctx, "sqlite.history.read")
        with ctx.db.session() as s:
            repo = TaskRepository(s)
            task = None
            if payload.get("task_id"):
                try:
                    task = repo.get(payload["task_id"])
                except NotFoundError:
                    task = None
            elif payload.get("query"):
                q = payload["query"].lower()
                matches = [t for t in repo.list() if t.title.lower() in q or q in t.title.lower()]
                if len(matches) > 1:
                    return {"found": False, "ambiguous": [m.title for m in matches[:5]],
                            "message": "Hay varios pendientes que coinciden; indique cuál."}
                task = matches[0] if matches else None
            if task is None:
                return {"found": False, "message": "No encontré ese pendiente en la base de datos. Indique el título exacto."}
            last = repo.last_history(task.id)
            hist = [{"de": h.old_status, "a": h.new_status, "por": h.changed_by, "cuando": fmt_local(h.changed_at_utc),
                     "origen": h.source, "motivo": h.reason} for h in repo.history(task.id)]
            evs = list(s.scalars(select(CalendarEvent).where(CalendarEvent.task_id == task.id)))
            warnings = []
            if not task.owner:
                warnings.append("Sin responsable registrado.")
            if not task.due_at_utc:
                warnings.append("Sin fecha límite registrada.")
            if task.due_at_utc and task.due_at_utc < ctx.now and task.status not in TERMINAL_STATUSES:
                warnings.append("Vencido según la fecha registrada; no hay respuesta registrada.")
            act = tracking_service.last_activity(s, task)
            if (ctx.now - act).days >= ctx.settings.stale_days and task.status not in TERMINAL_STATUSES:
                warnings.append(f"Sin actualización confiable desde {fmt_local(act)}.")
            return {
                "found": True, "task_id": task.id, "title": task.title, "registered_status": task.status,
                "status_set_by": last.changed_by if last else None,
                "status_set_at": fmt_local(last.changed_at_utc) if last else None,
                "status_source": last.source if last else None, "history": hist, "warnings": warnings,
                "answer": task.answer,
                "reminders": [{"cuando": fmt_local(e.start_utc), "estado": e.status} for e in evs],
                "message": f"Estado registrado: «{task.status}» (fuente: historial en SQLite).",
            }
