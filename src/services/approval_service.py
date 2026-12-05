"""Revisión humana de propuestas de agentes. Solo aquí una propuesta se convierte en cambio."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

from src.config import Settings
from src.db import Database
from src.models import utcnow
from src.repositories.audit import AuditRepository, new_correlation_id
from src.repositories.tasks import ConcurrencyError, TaskRepository
from src.schemas import TaskCreate, TaskEdit
from src.services import calendar_ics, own_calendar
from src.services.google_calendar import GoogleCalendarService
from src.services.task_service import TaskService

if TYPE_CHECKING:
    from src.services.request_service import RequestService


@dataclass
class ApprovalOutcome:
    ok: bool
    message: str
    task_id: str | None = None


class ProposalNotPendingError(Exception):
    pass


class ApprovalService:
    def __init__(self, db: Database, audit: AuditRepository, tasks: TaskService, settings: Settings,
                 google: GoogleCalendarService | None = None, requests: RequestService | None = None):
        self.requests = requests
        self.db = db
        self.audit = audit
        self.tasks = tasks
        self.settings = settings
        self.google = google

    def _decide(self, pid: str, status: str, actor: str, note: str | None) -> None:
        with self.db.session() as s:
            p = TaskRepository(s).get_proposal(pid)
            p.status, p.decided_by, p.decided_at, p.decision_note = status, actor, utcnow(), note

    def reject(self, pid: str, actor: str, note: str = "") -> None:
        actor = TaskService._check_human(actor)
        with self.db.session() as s:
            p = TaskRepository(s).get_proposal(pid)
            if p.status != "pending":
                raise ProposalNotPendingError(f"La propuesta ya fue decidida ({p.status})")
            cid = p.correlation_id
        self._decide(pid, "rejected", actor, note)
        self.audit.record("revision_humana", "rechazar_propuesta", "ok", {"proposal_id": pid, "actor": actor},
                          note or "rechazada", ["sqlite.proposed_actions.update"], cid)

    def approve(self, pid: str, actor: str, overrides: dict | None = None) -> ApprovalOutcome:
        actor = TaskService._check_human(actor)
        with self.db.session() as s:
            p = TaskRepository(s).get_proposal(pid)
            if p.status != "pending":
                raise ProposalNotPendingError(f"La propuesta ya fue decidida ({p.status})")
            action, task_id, payload, cid = p.action_type, p.task_id, json.loads(p.payload_json), p.correlation_id
        cid = cid or new_correlation_id()
        try:
            out = self._execute(action, task_id, payload, actor, overrides or {}, cid, pid)
        except ConcurrencyError as e:
            self._decide(pid, "failed", actor, f"Obsoleta: {e}")
            self.audit.record("revision_humana", f"aprobar:{action}", "error", {"proposal_id": pid}, str(e),
                              ["sqlite"], cid, error=str(e))
            return ApprovalOutcome(False, f"La tarea cambió desde la propuesta; no se aplicó. {e}", task_id)
        except Exception as e:  # noqa: BLE001
            self.audit.record("revision_humana", f"aprobar:{action}", "error", {"proposal_id": pid}, str(e),
                              ["sqlite"], cid, error=str(e))
            raise
        self._decide(pid, "approved" if out.ok else "failed", actor, out.message)
        self.audit.record("revision_humana", f"aprobar:{action}", "ok" if out.ok else "error",
                          {"proposal_id": pid, "actor": actor, "overrides": list((overrides or {}).keys())},
                          out.message, ["sqlite.proposed_actions.update"], cid)
        return out

    # ------------------------------------------------------------------
    def _execute(self, action: str, task_id: str | None, payload: dict, actor: str, overrides: dict,
                 cid: str, proposal_id: str | None = None) -> ApprovalOutcome:
        if action == "registrar_pendientes":
            skip = set(overrides.get("excluir", []))
            created, slots = [], []
            for idx, it in enumerate(payload["items"]):
                if idx in skip:
                    continue
                t = self.tasks.create_task(TaskCreate(
                    title=it["title"], description=it["description"],
                    owner=it.get("owner") or (actor if it["kind"] == "revision_ficha" else None),
                    priority="alta" if it.get("critica") else "media",
                    due_at_utc=datetime.fromisoformat(it["due_at_utc"]), source="agente_4_seguimiento",
                    request_id=payload["request_id"], kind=it["kind"], field_key=it.get("field_key")),
                    actor, cid, origin="aprobacion_humana")
                with self.db.session() as s:
                    ev = own_calendar.create_event(
                        s, title=f"Seguimiento: {it['title'][:200]}", start_utc=datetime.fromisoformat(it["reminder_utc"]),
                        created_by=actor, task_id=t.id, request_id=payload["request_id"],
                        description=it["description"], proposal_id=proposal_id)
                created.append(t.id)
                slots.append(ev.start_utc)
            return ApprovalOutcome(True, f"{len(created)} pendientes registrados, cada uno con recordatorio en el "
                                         "calendario propio (sin traslapes).", created[0] if created else None)
        if action in ("programar_recordatorio", "reprogramar_recordatorio"):
            task = self.tasks.get_task(task_id)
            if task.status in ("completada", "cancelada"):
                return ApprovalOutcome(False, "El pendiente ya está cerrado; no se programa recordatorio.", task_id)
            with self.db.session() as s:
                if action == "reprogramar_recordatorio":
                    own_calendar.resolve_task_events(s, task_id, "cancelado")
                ev = own_calendar.create_event(s, title=f"Seguimiento: {task.title[:200]}",
                                               start_utc=datetime.fromisoformat(payload["reminder_utc"]),
                                               created_by=actor, task_id=task_id, request_id=task.request_id,
                                               description=task.description, proposal_id=proposal_id)
            msg = f"Recordatorio programado para {ev.start_utc.isoformat()}."
            if action == "reprogramar_recordatorio" and payload.get("new_due_utc"):
                self.tasks.edit_task(task_id, task.revision,
                                     TaskEdit(due_at_utc=datetime.fromisoformat(payload["new_due_utc"])), actor, cid)
                msg += " Nuevo plazo de respuesta registrado."
            return ApprovalOutcome(True, msg, task_id)
        if action in ("solicitar_actualizacion_estado", "solicitar_informacion"):
            texto = payload.get("motivo") or payload.get("faltantes") or ""
            dirigido = payload.get("dirigido_a") or "persona coordinadora"
            self.tasks.add_comment(task_id, actor,
                                   f"[Seguimiento · Agente 4, aprobado por {actor}] Se solicita a {dirigido}: "
                                   f"{'confirmar el estado real' if action.endswith('estado') else 'completar datos'}. "
                                   f"Detalle: {texto}")
            return ApprovalOutcome(True, "Solicitud registrada como comentario. No se envió ninguna notificación "
                                         "externa ni se cambió el estado.", task_id)
        if action == "registrar_respuesta":
            # La persona puede corregir la respuesta antes de aprobarla.
            respuesta = (overrides.get("respuesta") or payload["respuesta"]).strip()
            self.requests.answer_question(task_id, respuesta, actor)
            return ApprovalOutcome(True, "Respuesta registrada: la pregunta quedó completada y su campo confirmado.",
                                   task_id)
        raise ValueError(f"Tipo de propuesta desconocido: {action}")

    def export_ics(self, task_id: str, actor: str, cid: str | None = None) -> str:
        task = self.tasks.get_task(task_id)
        path = calendar_ics.write_ics(task)
        with self.db.session() as s:
            TaskRepository(s).upsert_calendar_link(task_id, "ics", event_id=calendar_ics.event_uid(task_id),
                                                   sync_status="exportado", last_sync_at=utcnow(), last_error=None,
                                                   last_synced_revision=task.revision)
        self.audit.record("calendario_ics", "exportar", "ok", {"task_id": task_id, "actor": actor},
                          {"archivo": path.name, "uid": calendar_ics.event_uid(task_id), "rev": task.revision},
                          ["icalendar", "filesystem.write"], cid)
        return f"ICS exportado ({path.name}). Importarlo manualmente no sincroniza estados."
