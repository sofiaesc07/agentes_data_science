"""Esquemas Pydantic de entrada/salida (validación en código, no en el prompt)."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Status = Literal["pendiente", "en_progreso", "en_revision", "bloqueada", "completada", "cancelada"]
Priority = Literal["baja", "media", "alta", "critica"]
Outcome = Literal["ok", "denegado", "error", "escalado", "info_incompleta"]


def _aware(v: datetime | None) -> datetime | None:
    if v is not None and v.tzinfo is None:
        raise ValueError("La fecha debe incluir zona horaria")
    return v


class TaskCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=4000)
    owner: str | None = Field(default=None, max_length=120)
    priority: Priority = "media"
    due_at_utc: datetime | None = None
    source: str = Field(default="manual", max_length=40)
    is_demo: bool = False
    request_id: str | None = None
    kind: Literal["pregunta", "revision_ficha", "accion"] = "accion"
    field_key: str | None = Field(default=None, max_length=60)

    _v_due = field_validator("due_at_utc")(_aware)

    @field_validator("owner")
    @classmethod
    def _empty_owner_is_none(cls, v: str | None) -> str | None:
        return v or None


class TaskEdit(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    owner: str | None = Field(default=None, max_length=120)
    priority: Priority | None = None
    due_at_utc: datetime | None = None
    clear_owner: bool = False
    clear_due: bool = False

    _v_due = field_validator("due_at_utc")(_aware)


class StatusChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    new_status: Status
    reason: str = Field(default="", max_length=1000)


# ---------- Contratos JSON entre agentes (propuesta: "se pasan información en JSON con un esquema definido")

class Elemento(BaseModel):
    """Elemento identificado por el Agente 1. La evidencia es un fragmento LITERAL de la solicitud."""
    campo: str
    valor: str = Field(min_length=1, max_length=2000)
    evidencia: str = Field(min_length=1, max_length=2000)
    metodo: str = "patron"
    ambiguo: bool = False
    nota: str = ""


class InterpretationOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    es_solicitud: bool
    elementos: dict[str, list[Elemento]]
    fechas_relativas: list[str] = Field(default_factory=list)
    modo: str = "reglas"
    # Propuestas del LLM con cita literal que no correspondían al campo; quedan en la bitácora.
    descartados_llm: list[dict] = Field(default_factory=list)


class Question(BaseModel):
    campo: str
    pregunta: str
    motivo: str
    critica: bool = True


class ValidationIssue(BaseModel):
    campo: str
    tipo: Literal["faltante", "vago", "contradiccion", "ambiguo", "no_medible", "fecha_incoherente",
                  "por_confirmar"]
    severidad: Literal["error", "advertencia"]
    mensaje: str


class ValidationOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    issues: list[ValidationIssue]
    preguntas: list[Question]
    faltantes_obligatorios: list[str]
    decision: Literal["preguntar", "lista_para_ficha"]


class SpecField(BaseModel):
    clave: str
    etiqueta: str
    obligatorio: bool
    valor: str | list[str] | None = None
    estado: Literal["confirmado", "extraido", "pendiente", "por_aclarar"]
    evidencia: str = ""
    nota: str = ""


class SpecOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plantilla: str
    plantilla_version: int
    campos: list[SpecField]
    cobertura_pct: float
    pendientes: list[str]


class Finding(BaseModel):
    """Hallazgo del Agente 4 sobre una tarea, calculado por reglas deterministas."""
    task_id: str
    title: str
    kind: Literal[
        "vencida", "por_vencer", "informacion_incompleta", "sin_actualizacion",
        "bloqueada", "sin_confirmacion", "calendario_desactualizado", "sin_recordatorio", "conflicto_calendario",
    ]
    severity: Literal["alta", "media", "baja"]
    message: str
    recommendation: str
    status: str
    owner: str | None = None
    due_at_utc: datetime | None = None


class AgentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    agent: str
    action: str
    requested_by: str = Field(min_length=1, max_length=120)
    payload: dict[str, Any] = Field(default_factory=dict)


class AgentResult(BaseModel):
    agent: str
    action: str
    outcome: Outcome
    message: str
    correlation_id: str
    data: dict[str, Any] = Field(default_factory=dict)
    proposal_ids: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
