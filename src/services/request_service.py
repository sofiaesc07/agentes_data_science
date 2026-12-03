"""Solicitudes de negocio, fichas, rondas de aclaración y respuestas (acciones HUMANAS).

Así se entera el sistema del estado de un pendiente: una persona registra en la app que
envió una ronda de preguntas (pendiente → en_progreso) y luego registra la respuesta del
solicitante (pendiente → completada, con la respuesta como evidencia).
"""
from __future__ import annotations

import json
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select

from src.db import Database
from src.domain.template import load_template
from src.models import ClarificationRound, Request, SpecVersion, Task, utcnow
from src.repositories.audit import AuditRepository, new_correlation_id
from src.repositories.tasks import ConcurrencyError, NotFoundError, TaskRepository
from src.schemas import StatusChange
from src.services import own_calendar
from src.services.task_service import TaskService


class RequestCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    raw_text: str = Field(min_length=20, max_length=20000)
    case_id: str | None = Field(default=None, max_length=40)
    channel: str = "correo"
    received_at_utc: datetime | None = None
    is_evaluation: bool = False
    is_demo: bool = False

    @field_validator("channel")
    @classmethod
    def _ch(cls, v: str) -> str:
        if v not in {"correo", "reunion", "documento"}:
            raise ValueError("canal debe ser correo, reunion o documento")
        return v

    @field_validator("received_at_utc")
    @classmethod
    def _aware(cls, v):
        if v is not None and v.tzinfo is None:
            raise ValueError("fecha sin zona horaria")
        return v


class RequestService:
    def __init__(self, db: Database, audit: AuditRepository, tasks: TaskService):
        self.db = db
        self.audit = audit
        self.tasks = tasks

    # ---------------- lectura
    def get(self, request_id: str) -> Request:
        with self.db.session() as s:
            r = s.get(Request, request_id)
            if r is None:
                raise NotFoundError(f"Solicitud {request_id} no existe")
            return r

    def list(self) -> list[Request]:
        with self.db.session() as s:
            return list(s.scalars(select(Request).order_by(Request.received_at_utc.desc())))

    def confirmed(self, request_id: str) -> dict:
        return json.loads(self.get(request_id).confirmed_json or "{}")

    def specs(self, request_id: str) -> list[SpecVersion]:
        with self.db.session() as s:
            return list(s.scalars(select(SpecVersion).where(SpecVersion.request_id == request_id)
                                  .order_by(SpecVersion.version)))

    def latest_spec(self, request_id: str) -> SpecVersion | None:
        sp = self.specs(request_id)
        return sp[-1] if sp else None

    def rounds(self, request_id: str) -> list[ClarificationRound]:
        with self.db.session() as s:
            return list(s.scalars(select(ClarificationRound).where(ClarificationRound.request_id == request_id)
                                  .order_by(ClarificationRound.number)))

    def pendientes(self, request_id: str) -> list[Task]:
        with self.db.session() as s:
            return list(s.scalars(select(Task).where(Task.request_id == request_id).order_by(Task.created_at_utc)))

    # ---------------- escritura (humana)
    def create(self, data: RequestCreate, actor: str) -> Request:
        actor = TaskService._check_human(actor)
        with self.db.session() as s:
            if data.case_id and s.scalar(select(Request).where(Request.case_id == data.case_id)):
                raise ValueError(f"Ya existe una solicitud con case_id {data.case_id}")
            r = Request(raw_text=data.raw_text, case_id=data.case_id or None, channel=data.channel,
                        received_at_utc=data.received_at_utc or utcnow(), created_by=actor,
                        is_evaluation=data.is_evaluation, is_demo=data.is_demo)
            s.add(r)
            s.flush()
        self.audit.record("servicio_solicitudes", "registrar_solicitud", "ok",
                          {"case_id": data.case_id, "canal": data.channel, "chars": len(data.raw_text), "actor": actor},
                          {"request_id": r.id}, ["sqlite.requests.insert"])
        return r

    def update_meta(self, request_id: str, actor: str, title: str | None = None, requester: str | None = None,
                    cancel: bool = False) -> Request:
        """Edición humana de datos generales del proyecto (título, solicitante) o cancelación."""
        actor = TaskService._check_human(actor)
        with self.db.session() as s:
            r = s.get(Request, request_id)
            if r is None:
                raise NotFoundError(f"Solicitud {request_id} no existe")
            if title is not None and title.strip():
                r.title = title.strip()[:200]
            if requester is not None and requester.strip():
                r.requester = requester.strip()[:160]
            if cancel:
                if r.status == "aprobada":
                    raise ValueError("Una solicitud aprobada no se puede cancelar")
                r.status = "cancelada"
            r.revision += 1
        self.audit.record("servicio_solicitudes", "editar_solicitud", "ok",
                          {"request_id": request_id, "actor": actor, "cancel": cancel}, "datos actualizados",
                          ["sqlite.requests.update"])
        return self.get(request_id)

    def save_spec(self, request_id: str, spec: dict, coverage: float, missing: list[str], issues: list[dict],
                  correlation_id: str, title: str | None, requester: str | None, has_questions: bool,
                  edited_by_human: bool = False) -> SpecVersion:
        """Guarda un BORRADOR de ficha (no es una aprobación). Llamado por el orquestador o por edición humana."""
        with self.db.session() as s:
            r = s.get(Request, request_id)
            n = (s.scalar(select(func.max(SpecVersion.version)).where(SpecVersion.request_id == request_id)) or 0) + 1
            sv = SpecVersion(request_id=request_id, version=n, spec_json=json.dumps(spec, ensure_ascii=False),
                             coverage_pct=coverage, missing_json=json.dumps(missing, ensure_ascii=False),
                             issues_json=json.dumps(issues, ensure_ascii=False), correlation_id=correlation_id,
                             edited_by_human=edited_by_human)
            s.add(sv)
            if r.status not in ("aprobada", "cancelada"):
                r.status = "en_aclaracion" if has_questions else "ficha_lista"
            if title and not r.title:
                r.title = title[:200]
            if requester and not r.requester:
                r.requester = requester[:160]
            r.revision += 1
            s.flush()
            return sv

    def confirm_field(self, request_id: str, field: str, value: str | list[str], actor: str,
                      source: str = "usuario_ui", correlation_id: str | None = None) -> None:
        actor = TaskService._check_human(actor)
        load_template().get(field)  # valida la clave
        with self.db.session() as s:
            r = s.get(Request, request_id)
            data = json.loads(r.confirmed_json or "{}")
            data[field] = {"valor": value, "por": actor, "cuando": utcnow().isoformat(), "origen": source}
            r.confirmed_json = json.dumps(data, ensure_ascii=False)
            r.revision += 1
        self.audit.record("servicio_solicitudes", "confirmar_campo", "ok",
                          {"request_id": request_id, "campo": field, "actor": actor}, "campo confirmado",
                          ["sqlite.requests.update"], correlation_id)

    def record_round(self, request_id: str, task_ids: list[str], actor: str) -> ClarificationRound:
        """La persona declara que ENVIÓ estas preguntas al solicitante (el sistema no envía correos)."""
        actor = TaskService._check_human(actor)
        if not task_ids:
            raise ValueError("Seleccione al menos una pregunta")
        cid = new_correlation_id()
        tasks = [self.tasks.get_task(t) for t in task_ids]
        for t in tasks:
            if t.request_id != request_id or t.kind != "pregunta":
                raise ValueError("Solo se pueden enviar preguntas de esta solicitud")
            if t.status != "pendiente":
                raise ValueError(f"La pregunta «{t.title}» ya no está pendiente ({t.status})")
        r = self.get(request_id)
        lines = [f"{i}. {t.description.splitlines()[0]}" for i, t in enumerate(tasks, 1)]
        msg = (f"Hola {r.requester or ''},\n\nPara avanzar con «{r.title or 'su solicitud'}» necesitamos confirmar:\n\n"
               + "\n".join(lines) + "\n\nGracias.")
        for t in tasks:
            self.tasks.change_status(t.id, t.revision, StatusChange(new_status="en_progreso",
                                                                    reason="pregunta enviada al solicitante"),
                                     actor, correlation_id=cid)
        with self.db.session() as s:
            n = (s.scalar(select(func.max(ClarificationRound.number))
                          .where(ClarificationRound.request_id == request_id)) or 0) + 1
            rd = ClarificationRound(request_id=request_id, number=n, task_ids_json=json.dumps(task_ids),
                                    message_text=msg, sent_by=actor)
            s.add(rd)
            req = s.get(Request, request_id)
            if req.status == "recibida":
                req.status = "en_aclaracion"
        self.audit.record("servicio_solicitudes", "registrar_ronda_aclaracion", "ok",
                          {"request_id": request_id, "n_preguntas": len(task_ids), "actor": actor},
                          {"ronda": n}, ["sqlite.clarification_rounds.insert"], cid)
        return rd

    def answer_question(self, task_id: str, answer: str, actor: str) -> Task:
        """Registra la respuesta del solicitante: completa el pendiente, confirma el campo y resuelve sus recordatorios."""
        actor = TaskService._check_human(actor)
        answer = (answer or "").strip()
        if len(answer) < 2:
            raise ValueError("La respuesta está vacía")
        t = self.tasks.get_task(task_id)
        if t.kind not in ("pregunta",):
            raise ValueError("Solo las preguntas tienen respuesta")
        cid = new_correlation_id()
        if t.status == "pendiente":  # respondida sin ronda formal (p. ej., en una llamada)
            t = self.tasks.change_status(t.id, t.revision, StatusChange(new_status="en_progreso",
                                                                        reason="respuesta recibida"), actor,
                                         correlation_id=cid)
        t = self.tasks.change_status(t.id, t.revision, StatusChange(new_status="completada",
                                                                    reason=f"Respuesta: {answer[:300]}"),
                                     actor, correlation_id=cid)
        with self.db.session() as s:
            row = s.get(Task, task_id)
            row.answer, row.answered_at_utc = answer, utcnow()
            own_calendar.resolve_task_events(s, task_id, "resuelto")
        if t.field_key and t.request_id:
            value: str | list[str] = answer
            if load_template().get(t.field_key).tipo in ("lista", "lista_fuentes"):
                from src.domain.extraction import split_list
                value = split_list(answer)
            self.confirm_field(t.request_id, t.field_key, value, actor, "respuesta_solicitante", cid)
        self.audit.record("servicio_solicitudes", "registrar_respuesta", "ok",
                          {"task_id": task_id, "campo": t.field_key, "actor": actor, "len": len(answer)},
                          "pendiente completado y campo confirmado", ["sqlite.tasks.update", "calendario_propio"], cid)
        return self.tasks.get_task(task_id)

    def approve_spec(self, request_id: str, version: int, actor: str, accept_pending: bool = False) -> Request:
        actor = TaskService._check_human(actor)
        with self.db.session() as s:
            r = s.get(Request, request_id)
            sv = s.scalar(select(SpecVersion).where(SpecVersion.request_id == request_id,
                                                    SpecVersion.version == version))
            if sv is None:
                raise NotFoundError("Versión de ficha no existe")
            latest = s.scalar(select(func.max(SpecVersion.version)).where(SpecVersion.request_id == request_id))
            if version != latest:
                raise ConcurrencyError("Solo se puede aprobar la última versión de la ficha")
            missing = json.loads(sv.missing_json)
            if missing and not accept_pending:
                raise ValueError(f"La ficha tiene campos obligatorios pendientes: {', '.join(missing)}. "
                                 "Complételos o marque «aprobar con pendientes».")
            sv.approved = True
            r.status, r.approved_at_utc, r.approved_by = "aprobada", utcnow(), actor
            r.approved_with_pending = bool(missing)
            open_review = list(s.scalars(select(Task).where(Task.request_id == request_id,
                                                            Task.kind == "revision_ficha",
                                                            Task.status.in_(["pendiente", "en_progreso"]))))
        for t in open_review:
            if t.status == "pendiente":
                t = self.tasks.change_status(t.id, t.revision, StatusChange(new_status="en_progreso"), actor)
            self.tasks.change_status(t.id, t.revision, StatusChange(new_status="completada",
                                                                    reason=f"Ficha v{version} aprobada"), actor)
            with self.db.session() as s:
                own_calendar.resolve_task_events(s, t.id)
        self.audit.record("servicio_solicitudes", "aprobar_ficha", "ok",
                          {"request_id": request_id, "version": version, "actor": actor,
                           "con_pendientes": bool(missing)}, "ficha aprobada", ["sqlite.spec_versions.update"])
        return self.get(request_id)
