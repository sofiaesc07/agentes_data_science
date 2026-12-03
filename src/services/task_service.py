"""Reglas de negocio de tareas: creación, edición, transiciones de estado, comentarios.

Única puerta de escritura sobre el estado de una tarea. Solo humanos (o un conector
autenticado futuro) pueden cambiar estados; los agentes únicamente proponen.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from src.db import Database
from src.models import TERMINAL_STATUSES, Task, TaskComment, TaskStatusHistory, utcnow
from src.repositories.audit import AuditRepository, new_correlation_id
from src.repositories.tasks import TaskRepository
from src.schemas import StatusChange, TaskCreate, TaskEdit

# Transiciones permitidas (origen -> destinos). Cualquier otra es ilegal.
ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "pendiente": frozenset({"en_progreso", "bloqueada", "cancelada"}),
    "en_progreso": frozenset({"en_revision", "completada", "bloqueada", "pendiente", "cancelada"}),
    "en_revision": frozenset({"completada", "en_progreso", "bloqueada", "cancelada"}),
    "bloqueada": frozenset({"en_progreso", "pendiente", "cancelada"}),
    "completada": frozenset({"en_progreso"}),   # reabrir: requiere motivo
    "cancelada": frozenset({"pendiente"}),       # reactivar: requiere motivo
}
REASON_REQUIRED = {("completada", "en_progreso"), ("cancelada", "pendiente"), ("en_progreso", "bloqueada"),
                   ("pendiente", "bloqueada"), ("en_revision", "bloqueada")}

# Orígenes autorizados para cambiar estado. Los agentes NO están aquí.
STATE_CHANGE_SOURCES = frozenset({"usuario_ui", "aprobacion_humana", "conector_autenticado"})
AGENT_ACTOR_PREFIXES = ("agente", "agent", "sistema", "llm")


class InvalidTransitionError(Exception):
    pass


class UnauthorizedActorError(Exception):
    pass


def is_transition_allowed(old: str, new: str) -> bool:
    return new in ALLOWED_TRANSITIONS.get(old, frozenset())


def is_overdue(task: Task, now: datetime | None = None) -> bool:
    """Vencida es una propiedad calculada, no un estado."""
    now = now or utcnow()
    return task.due_at_utc is not None and task.status not in TERMINAL_STATUSES and task.due_at_utc < now


@dataclass
class TaskDetail:
    task: Task
    history: list[TaskStatusHistory]
    comments: list[TaskComment]


class TaskService:
    def __init__(self, db: Database, audit: AuditRepository):
        self.db = db
        self.audit = audit

    @staticmethod
    def _check_human(actor: str) -> str:
        actor = (actor or "").strip()
        if not actor:
            raise UnauthorizedActorError("Debe indicarse el usuario que realiza el cambio")
        if actor.lower().startswith(AGENT_ACTOR_PREFIXES):
            raise UnauthorizedActorError("Un agente no puede modificar tareas directamente; debe proponer la acción")
        return actor

    # --- lectura ---
    def list_tasks(self, **kw) -> list[Task]:
        with self.db.session() as s:
            return TaskRepository(s).list(**kw)

    def get_task(self, task_id: str) -> Task:
        with self.db.session() as s:
            return TaskRepository(s).get(task_id)

    def detail(self, task_id: str) -> TaskDetail:
        with self.db.session() as s:
            r = TaskRepository(s)
            return TaskDetail(r.get(task_id), r.history(task_id), r.comments(task_id))

    # --- escritura ---
    def create_task(self, data: TaskCreate, actor: str, correlation_id: str | None = None,
                    origin: str = "usuario_ui") -> Task:
        actor = self._check_human(actor)
        cid = correlation_id or new_correlation_id()
        with self.audit.run("servicio_tareas", "crear_tarea", data.model_dump(mode="json"), cid,
                            ["sqlite.tasks.insert"]) as rec:
            with self.db.session() as s:
                r = TaskRepository(s)
                t = r.add(Task(**data.model_dump()))
                r.add_history(task_id=t.id, old_status=None, new_status=t.status, changed_by=actor,
                              source=origin, reason="creación", correlation_id=cid)
            rec.set("ok", {"task_id": t.id, "owner": t.owner, "due": t.due_at_utc})
            return t

    def edit_task(self, task_id: str, expected_revision: int, edit: TaskEdit, actor: str,
                  correlation_id: str | None = None) -> Task:
        actor = self._check_human(actor)
        values = edit.model_dump(exclude_none=True, exclude={"clear_owner", "clear_due"})
        if edit.clear_owner:
            values["owner"] = None
        if edit.clear_due:
            values["due_at_utc"] = None
        with self.audit.run("servicio_tareas", "editar_tarea", {"task_id": task_id, **values},
                            correlation_id, ["sqlite.tasks.update"]) as rec:
            with self.db.session() as s:
                t = TaskRepository(s).update_with_revision(task_id, expected_revision, values)
            rec.set("ok", {"task_id": t.id, "revision": t.revision})
            return t

    def change_status(self, task_id: str, expected_revision: int, change: StatusChange, actor: str,
                      source: str = "usuario_ui", correlation_id: str | None = None) -> Task:
        cid = correlation_id or new_correlation_id()
        input_data = {"task_id": task_id, "new": change.new_status, "actor": actor, "source": source}
        try:
            actor = self._check_human(actor)
            if source not in STATE_CHANGE_SOURCES:
                raise UnauthorizedActorError(f"Origen '{source}' no autorizado para cambiar estados")
        except UnauthorizedActorError as e:
            self.audit.record("servicio_tareas", "cambiar_estado", "denegado", input_data, str(e),
                              ["governance.state_source"], cid)
            raise

        with self.db.session() as s:
            r = TaskRepository(s)
            t = r.get(task_id)
            old = t.status
            if not is_transition_allowed(old, change.new_status):
                msg = f"Transición no permitida: {old} → {change.new_status}"
                self.audit.record("servicio_tareas", "cambiar_estado", "denegado", input_data, msg,
                                  ["state_machine"], cid)
                raise InvalidTransitionError(msg)
            if (old, change.new_status) in REASON_REQUIRED and not change.reason.strip():
                msg = f"La transición {old} → {change.new_status} requiere un motivo"
                self.audit.record("servicio_tareas", "cambiar_estado", "denegado", input_data, msg,
                                  ["state_machine"], cid)
                raise InvalidTransitionError(msg)
            now = utcnow()
            values: dict = {"status": change.new_status}
            if change.new_status == "completada":
                values["completed_at_utc"] = now
            elif old == "completada":
                values["completed_at_utc"] = None
            t = r.update_with_revision(task_id, expected_revision, values)
            r.add_history(task_id=task_id, old_status=old, new_status=change.new_status, changed_by=actor,
                          changed_at_utc=now, source=source, reason=change.reason, correlation_id=cid)
        self.audit.record("servicio_tareas", "cambiar_estado", "ok", input_data,
                          {"old": old, "new": change.new_status, "revision": t.revision},
                          ["state_machine", "sqlite.tasks.update", "sqlite.task_status_history.insert"], cid)
        return t

    def add_comment(self, task_id: str, actor: str, body: str) -> TaskComment:
        actor = self._check_human(actor)
        body = (body or "").strip()
        if not body:
            raise ValueError("El comentario está vacío")
        if len(body) > 4000:
            raise ValueError("El comentario excede 4000 caracteres")
        with self.db.session() as s:
            r = TaskRepository(s)
            r.get(task_id)
            c = r.add_comment(task_id, actor, body)
        self.audit.record("servicio_tareas", "comentar", "ok", {"task_id": task_id, "len": len(body)},
                          {"comment_id": c.id}, ["sqlite.task_comments.insert"])
        return c
