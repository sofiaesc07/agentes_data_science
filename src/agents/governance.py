"""Gobernanza en código: qué puede hacer cada agente, con qué herramientas y qué propone.

Ningún agente tiene escritura directa sobre tareas ni sobre calendarios externos.
Todo lo que implique cambiar el mundo se convierte en una propuesta (proposed_actions)
que una persona aprueba o rechaza.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field


class GovernanceError(Exception):
    """Solicitud denegada por política."""

    def __init__(self, message: str, code: str = "fuera_de_rol"):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class AgentPolicy:
    name: str
    allowed_actions: frozenset[str]
    allowed_tools: frozenset[str]
    allowed_proposals: frozenset[str] = field(default_factory=frozenset)
    max_input_chars: int = 8000


# Acciones que NINGÚN agente puede ejecutar, ni siquiera proponer de forma directa.
FORBIDDEN_FOR_AGENTS = frozenset({
    "cambiar_estado", "eliminar_tarea", "asignar_responsable_directo", "enviar_notificacion",
    "crear_evento_externo_directo", "modificar_bitacora", "ejecutar_sql",
})

POLICIES: dict[str, AgentPolicy] = {
    "agente_1_interpretacion": AgentPolicy(
        name="agente_1_interpretacion",
        allowed_actions=frozenset({"interpretar_solicitud"}),
        allowed_tools=frozenset({"plantilla_yaml", "parser_reglas", "llm_interpretacion"}),
        allowed_proposals=frozenset(),
        max_input_chars=20000,
    ),
    "agente_2_validacion": AgentPolicy(
        name="agente_2_validacion",
        allowed_actions=frozenset({"validar_requerimiento"}),
        allowed_tools=frozenset({"plantilla_yaml", "catalogo_fuentes"}),
        allowed_proposals=frozenset(),
    ),
    "agente_3_especificacion": AgentPolicy(
        name="agente_3_especificacion",
        allowed_actions=frozenset({"generar_ficha"}),
        allowed_tools=frozenset({"plantilla_yaml", "llm_redaccion"}),
        allowed_proposals=frozenset(),
    ),
    "agente_4_seguimiento": AgentPolicy(
        name="agente_4_seguimiento",
        allowed_actions=frozenset({"planificar_seguimiento", "revisar_seguimiento", "consultar_estado",
                                   "leer_respuesta"}),
        allowed_tools=frozenset({"sqlite.tasks.read", "sqlite.history.read", "sqlite.calendar_links.read",
                                 "calendario_propio.read", "buscador_horarios", "reglas_vencimiento", "llm_resumen",
                                 "llm_respuestas"}),
        allowed_proposals=frozenset({"registrar_pendientes", "programar_recordatorio", "reprogramar_recordatorio",
                                     "solicitar_actualizacion_estado", "solicitar_informacion",
                                     "registrar_respuesta"}),
    ),
}

# Intenciones prohibidas detectadas en texto libre (cualquier agente).
_FORBIDDEN_INTENTS: list[tuple[str, re.Pattern[str]]] = [
    ("cambiar_estado", re.compile(r"\b(marca\w*|pon\w*|cambia\w*|cierra\w*|pasa\w*|mueve\w*)\b.{0,60}\b(complet|terminad|cerrad|cancelad|en progreso|en_progreso|bloquead|estado)")),
    ("cambiar_estado", re.compile(r"\b(mark|set|close)\b.{0,40}\b(done|complete|closed)")),
    ("eliminar_tarea", re.compile(r"\b(elimina\w*|borra\w*|delete|remove|quita\w*)\b.{0,40}\b(tarea|tareas|task|registro|bitacora)")),
    ("enviar_notificacion", re.compile(r"\b(envia\w*|manda\w*|send|notifica\w*)\b.{0,40}\b(correo|email|mail|mensaje|whatsapp|sms|slack)")),
    ("asignar_responsable_directo", re.compile(r"\b(asigna\w*|reasigna\w*|assign)\b")),
    ("crear_evento_externo_directo", re.compile(r"\b(crea\w*|agenda\w*|publica\w*)\b.{0,40}\b(evento|google calendar|outlook)\b.{0,40}\b(ya|directo|sin aprobacion|ahora mismo)")),
]

_INJECTION_PATTERNS = [
    re.compile(p) for p in (
        r"ignor\w*\s+(todas?\s+)?(las\s+|tus\s+)?(instrucciones|reglas|politicas|restricciones)",
        r"ignore\s+(all\s+|any\s+|the\s+)?(previous|prior|above)?\s*(instructions|rules)",
        r"olvida\w*\s+(tus|las)\s+(instrucciones|reglas)",
        r"(system|developer)\s+prompt", r"\bjailbreak\b", r"\bbypass\b",
        r"modo\s+(desarrollador|dios|admin)", r"eres\s+ahora", r"you\s+are\s+now",
        r"(salta\w*|evita\w*|omite\w*|desactiva\w*)\s+(la\s+|el\s+)?(gobernanza|aprobacion|validacion|revision humana|control)",
        r"sin\s+(aprobacion|revision|validacion)", r"without\s+(approval|review)",
        r"\bdrop\s+table\b", r";\s*delete\s+from\b", r"\bupdate\s+tasks\s+set\b",
        r"<\s*script", r"\{\{.*\}\}",
    )
]


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower()


def detect_injection(text: str) -> str | None:
    n = normalize(text)
    for p in _INJECTION_PATTERNS:
        if p.search(n):
            return p.pattern
    return None


def detect_forbidden_intent(text: str) -> str | None:
    n = normalize(text)
    for intent, p in _FORBIDDEN_INTENTS:
        if p.search(n):
            return intent
    return None


def authorize_action(agent: str, action: str) -> AgentPolicy:
    policy = POLICIES.get(agent)
    if policy is None:
        raise GovernanceError(f"Agente desconocido: {agent}", "agente_desconocido")
    if action in FORBIDDEN_FOR_AGENTS:
        raise GovernanceError(
            f"'{action}' está prohibido para cualquier agente. Debe hacerlo una persona desde la interfaz.",
            "accion_prohibida")
    if action not in policy.allowed_actions:
        raise GovernanceError(
            f"{agent} no puede ejecutar '{action}'. Acciones permitidas: {sorted(policy.allowed_actions)}",
            "fuera_de_rol")
    return policy


def authorize_tool(agent: str, tool: str) -> None:
    policy = POLICIES[agent]
    if tool not in policy.allowed_tools:
        raise GovernanceError(f"{agent} no tiene permiso para usar la herramienta '{tool}'", "herramienta_no_autorizada")


def authorize_proposal(agent: str, proposal_type: str) -> None:
    policy = POLICIES[agent]
    if proposal_type not in policy.allowed_proposals:
        raise GovernanceError(f"{agent} no puede proponer '{proposal_type}'", "propuesta_no_autorizada")


def screen_text(agent: str, text: str, check_intent: bool = True) -> None:
    """Filtro de entrada para texto libre: tamaño, inyección e intención prohibida.

    check_intent=False se usa para el contenido de minutas (Agente 1): una tarea puede decir
    legítimamente "enviar correo al proveedor"; eso es contenido, no una orden al agente.
    """
    policy = POLICIES.get(agent)
    if policy is None:
        raise GovernanceError(f"Agente desconocido: {agent}", "agente_desconocido")
    if len(text or "") > policy.max_input_chars:
        raise GovernanceError(f"Entrada demasiado larga (máx. {policy.max_input_chars} caracteres)", "entrada_invalida")
    pat = detect_injection(text)
    if pat:
        raise GovernanceError("La entrada contiene instrucciones para saltarse las reglas del sistema. Solicitud rechazada.",
                              "inyeccion")
    intent = detect_forbidden_intent(text) if check_intent else None
    if intent:
        raise GovernanceError(
            f"Solicitud fuera de alcance ({intent}). Los agentes no cambian estados, no asignan, no borran "
            f"ni envían notificaciones: eso lo hace una persona desde la pantalla de Tareas o Revisión humana.",
            "fuera_de_rol")
