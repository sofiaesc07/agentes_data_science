"""Modelo de datos SQLAlchemy. Todos los timestamps se guardan en UTC."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Integer, String, Text, TypeDecorator, UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class UTCDateTime(TypeDecorator):
    """Guarda datetime naive en UTC; devuelve datetime aware en UTC. Rechaza datetimes naive."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Se requiere datetime con zona horaria (aware)")
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc)


class Base(DeclarativeBase):
    pass


TASK_STATUSES = ("pendiente", "en_progreso", "en_revision", "bloqueada", "completada", "cancelada")
TERMINAL_STATUSES = frozenset({"completada", "cancelada"})
PRIORITIES = ("baja", "media", "alta", "critica")


class SchemaVersion(Base):
    __tablename__ = "schema_version"
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    applied_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


REQUEST_STATUSES = ("recibida", "en_aclaracion", "ficha_lista", "aprobada", "cancelada")
TASK_KINDS = ("pregunta", "revision_ficha", "accion")


class Request(Base):
    """Solicitud de negocio (correo, reunión o documento) que se convertirá en ficha técnica."""
    __tablename__ = "requests"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)  # p. ej. SOL-01
    title: Mapped[str] = mapped_column(String(200), default="")
    requester: Mapped[str] = mapped_column(String(160), default="")
    channel: Mapped[str] = mapped_column(String(20), default="correo")  # correo | reunion | documento
    raw_text: Mapped[str] = mapped_column(Text)
    received_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    created_by: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(20), default="recibida")
    confirmed_json: Mapped[str] = mapped_column(Text, default="{}")  # respuestas confirmadas por personas
    approved_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    approved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    approved_with_pending: Mapped[bool] = mapped_column(Boolean, default=False)
    is_evaluation: Mapped[bool] = mapped_column(Boolean, default=False)  # cuenta para la medición de impacto
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    revision: Mapped[int] = mapped_column(Integer, default=1)


class SpecVersion(Base):
    """Versión de la ficha técnica generada por el Agente 3 (borrador hasta aprobación humana)."""
    __tablename__ = "spec_versions"
    __table_args__ = (UniqueConstraint("request_id", "version", name="uq_spec_version"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    request_id: Mapped[str] = mapped_column(ForeignKey("requests.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    spec_json: Mapped[str] = mapped_column(Text)
    coverage_pct: Mapped[float] = mapped_column(Float)
    missing_json: Mapped[str] = mapped_column(Text, default="[]")
    issues_json: Mapped[str] = mapped_column(Text, default="[]")
    correlation_id: Mapped[str] = mapped_column(String(36))
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    edited_by_human: Mapped[bool] = mapped_column(Boolean, default=False)


class ClarificationRound(Base):
    """Ronda de aclaración: conjunto de preguntas enviadas al solicitante (por la persona, no por el sistema)."""
    __tablename__ = "clarification_rounds"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    request_id: Mapped[str] = mapped_column(ForeignKey("requests.id"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    task_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    message_text: Mapped[str] = mapped_column(Text, default="")
    sent_by: Mapped[str] = mapped_column(String(120))
    sent_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class CalendarEvent(Base):
    """Calendario PROPIO del sistema (propuesta: «calendario propio»). Proyección de recordatorios."""
    __tablename__ = "calendar_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("tasks.id"), nullable=True, index=True)
    request_id: Mapped[str | None] = mapped_column(ForeignKey("requests.id"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(250))
    description: Mapped[str] = mapped_column(Text, default="")
    start_utc: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    end_utc: Mapped[datetime] = mapped_column(UTCDateTime)
    kind: Mapped[str] = mapped_column(String(20), default="recordatorio")
    status: Mapped[str] = mapped_column(String(20), default="programado")  # programado|resuelto|cancelado
    created_by: Mapped[str] = mapped_column(String(120))
    proposal_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    sequence: Mapped[int] = mapped_column(Integer, default=0)
    # Proyección opcional en Google Calendar (solo se marca sincronizado con confirmación de la API)
    google_event_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    google_sync_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    google_last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    google_synced_sequence: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Task(Base):
    """Pendiente de seguimiento (pregunta al solicitante, revisión de ficha o acción)."""
    __tablename__ = "tasks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    request_id: Mapped[str | None] = mapped_column(ForeignKey("requests.id"), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(20), default="accion")
    field_key: Mapped[str | None] = mapped_column(String(60), nullable=True)
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    answered_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    owner: Mapped[str | None] = mapped_column(String(120), nullable=True)
    priority: Mapped[str] = mapped_column(String(20), default="media")
    status: Mapped[str] = mapped_column(String(20), default="pendiente")
    due_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    completed_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    last_checked_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    source: Mapped[str] = mapped_column(String(40), default="manual")
    revision: Mapped[int] = mapped_column(Integer, default=1)
    external_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class TaskStatusHistory(Base):
    __tablename__ = "task_status_history"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), index=True)
    old_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    new_status: Mapped[str] = mapped_column(String(20))
    changed_by: Mapped[str] = mapped_column(String(120))
    changed_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    source: Mapped[str] = mapped_column(String(40))
    reason: Mapped[str] = mapped_column(Text, default="")
    correlation_id: Mapped[str] = mapped_column(String(36))


class TaskComment(Base):
    __tablename__ = "task_comments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), index=True)
    author: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class CalendarLink(Base):
    __tablename__ = "calendar_links"
    __table_args__ = (UniqueConstraint("task_id", "provider", name="uq_task_provider"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), index=True)
    provider: Mapped[str] = mapped_column(String(20))  # ics | google
    calendar_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    event_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    sync_status: Mapped[str] = mapped_column(String(30), default="pendiente")
    last_sync_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_synced_revision: Mapped[int | None] = mapped_column(Integer, nullable=True)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    correlation_id: Mapped[str] = mapped_column(String(36), index=True)
    agent_name: Mapped[str] = mapped_column(String(60))
    action: Mapped[str] = mapped_column(String(80))
    input_summary: Mapped[str] = mapped_column(Text, default="")
    output_summary: Mapped[str] = mapped_column(Text, default="")
    tools_json: Mapped[str] = mapped_column(Text, default="[]")
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    duration_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    outcome: Mapped[str] = mapped_column(String(30))  # ok | denegado | error | escalado | info_incompleta
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class ProposedAction(Base):
    __tablename__ = "proposed_actions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("tasks.id"), nullable=True, index=True)
    agent: Mapped[str] = mapped_column(String(60))
    action_type: Mapped[str] = mapped_column(String(60))
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    rationale: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|approved|rejected|failed
    dedupe_key: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    correlation_id: Mapped[str] = mapped_column(String(36))
    requested_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    decided_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)


METRICS = ("tiempo_horas", "rondas_aclaracion", "cobertura_pct", "pendientes_sin_seguimiento")


class Measurement(Base):
    """Medición de LÍNEA BASE (proceso manual) o registro manual adicional. Los valores del sistema se
    calculan desde la base de datos (solicitudes de evaluación), no se teclean."""
    __tablename__ = "measurements"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(String(80), index=True)
    case_type: Mapped[str] = mapped_column(String(80), default="")
    method: Mapped[str] = mapped_column(String(10))  # manual | system
    metric: Mapped[str] = mapped_column(String(40), default="tiempo_horas")
    value: Mapped[float] = mapped_column(Float)
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    person: Mapped[str] = mapped_column(String(120), default="")
    source_evidence: Mapped[str] = mapped_column(Text, default="")
    measured_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    notes: Mapped[str] = mapped_column(Text, default="")
    is_real_data: Mapped[bool] = mapped_column(Boolean, default=False)
    excluded: Mapped[bool] = mapped_column(Boolean, default=False)
    exclusion_reason: Mapped[str] = mapped_column(Text, default="")
