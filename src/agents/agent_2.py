"""AGENTE 2 — Validación (según la propuesta).

Identifica información faltante, contradicciones y las preguntas necesarias para completar el
requerimiento, usando la lista de campos obligatorios de la plantilla .yaml. También aplica la
retroalimentación docente: una fuente genérica («base de datos 1», «fuente X») no cuenta; se pide
el sistema y la tabla/archivo exactos.
Entrada: InterpretationOutput + campos confirmados. Salida: ValidationOutput. No escribe en BD.
"""
from __future__ import annotations

import re
from datetime import date, datetime

from pydantic import ValidationError

from src.agents.base import AgentContext, BaseAgent
from src.agents.governance import GovernanceError
from src.domain.sources import assess_source, norm
from src.domain.template import load_template
from src.schemas import InterpretationOutput, Question, ValidationIssue, ValidationOutput

_MEASURABLE = re.compile(r"(\d|cuadr|coincid|igual|menor|mayor|al menos|maximo|minimo|todos|cada|100)")


class RequirementValidationAgent(BaseAgent):
    name = "agente_2_validacion"
    display_name = "Agente 2 — Validación"
    system_prompt = (
        "Eres el Agente de validación. Comparas los elementos identificados contra los campos obligatorios de la "
        "plantilla, detectas faltantes, fuentes genéricas, contradicciones y criterios no medibles, y redactas las "
        "preguntas mínimas para el solicitante. No completas información ni la supones."
    )

    def run(self, action: str, payload: dict, ctx: AgentContext) -> dict:
        try:
            interp = InterpretationOutput.model_validate(payload["interpretacion"])
        except (ValidationError, KeyError) as e:
            raise GovernanceError(f"Entrada inválida para validación: se esperaba el JSON del Agente 1 ({e.__class__.__name__})",
                                  "entrada_invalida")
        confirmed: dict = payload.get("confirmados", {}) or {}
        received = datetime.fromisoformat(payload["recibida_utc"]).date() if payload.get("recibida_utc") else None
        template = load_template()
        self.use_tool(ctx, "plantilla_yaml")
        self.use_tool(ctx, "catalogo_fuentes")
        issues: list[ValidationIssue] = []
        questions: list[Question] = []
        faltantes: list[str] = []

        def ask(campo: str, motivo: str, pregunta: str | None = None, critica: bool = True):
            if not any(q.campo == campo for q in questions):
                questions.append(Question(campo=campo, pregunta=pregunta or template.get(campo).pregunta,
                                          motivo=motivo, critica=critica))

        for f in template.campos:
            conf = confirmed.get(f.clave)
            els = interp.elementos.get(f.clave, [])
            if conf:
                # Lo confirmado por una persona manda, pero una fuente confirmada sigue debiendo ser específica.
                if f.clave == "fuentes_datos":
                    vals = conf["valor"] if isinstance(conf["valor"], list) else [conf["valor"]]
                    vagas = [v for v in vals if not assess_source(v)[0]]
                    if vagas:
                        issues.append(ValidationIssue(campo=f.clave, tipo="vago", severidad="error",
                                                      mensaje=f"Fuente confirmada aún genérica: {', '.join(vagas)}"))
                        faltantes.append(f.clave)
                        ask(f.clave, "La fuente confirmada no identifica sistema y tabla/archivo.")
                continue
            if not els:
                if f.obligatorio:
                    faltantes.append(f.clave)
                    issues.append(ValidationIssue(campo=f.clave, tipo="faltante", severidad="error",
                                                  mensaje=f"No se encontró «{f.etiqueta}» en la solicitud."))
                    ask(f.clave, "Campo obligatorio ausente en la solicitud.")
                continue
            # Propuesta del LLM que no se pudo verificar: no cuenta hasta que alguien la confirme. Solo se le
            # pregunta al solicitante por los obligatorios; los opcionales los revisa quien aprueba la ficha.
            if f.clave != "fecha_limite" and all(e.metodo == "llm" and e.ambiguo for e in els):
                propuesta = "; ".join(e.valor for e in els)[:300]
                issues.append(ValidationIssue(campo=f.clave, tipo="por_confirmar", severidad="error",
                                              mensaje=f"Propuesta del LLM sin confirmar: «{propuesta}»."))
                if f.obligatorio:
                    faltantes.append(f.clave)
                    ask(f.clave, "El LLM propuso un valor que las reglas no pueden verificar.",
                        f"Sobre «{f.etiqueta}», entendimos: «{propuesta}». ¿Es correcto? Si no, {f.pregunta}")
                continue
            # Fuentes genéricas
            if f.clave == "fuentes_datos":
                vagas = [e for e in els if e.ambiguo]
                buenas = [e for e in els if not e.ambiguo]
                for e in vagas:
                    issues.append(ValidationIssue(campo=f.clave, tipo="vago", severidad="error" if not buenas else "advertencia",
                                                  mensaje=f"Fuente genérica «{e.valor}»: {e.nota}"))
                if vagas:
                    if not buenas:
                        faltantes.append(f.clave)
                    ask(f.clave, f"Fuentes sin sistema/tabla identificables: {', '.join(e.valor for e in vagas)}.",
                        f"Mencionaron «{', '.join(e.valor for e in vagas)}». ¿De qué sistema y tabla/archivo exactos se "
                        "trata? (p. ej., tabla de facturación del ERP, historial de tickets del CRM, archivo mensual de "
                        "metas por tienda en Excel)", critica=not buenas)
            # Contradicciones de frecuencia
            if f.clave == "frecuencia_entrega":
                distintos = sorted({e.valor for e in els})
                if len(distintos) > 1:
                    issues.append(ValidationIssue(campo=f.clave, tipo="contradiccion", severidad="error",
                                                  mensaje=f"Frecuencias contradictorias: {', '.join(distintos)}."))
                    faltantes.append(f.clave)
                    ask(f.clave, "La solicitud menciona más de una frecuencia.",
                        f"La solicitud menciona frecuencia {' y '.join(distintos)}. ¿Cuál aplica para la entrega?")
            # Fechas
            if f.clave == "fecha_limite":
                claras = sorted({e.valor for e in els if not e.ambiguo})
                ambiguas = [e for e in els if e.ambiguo]
                if len(claras) > 1:
                    issues.append(ValidationIssue(campo=f.clave, tipo="contradiccion", severidad="error",
                                                  mensaje=f"Fechas límite distintas: {', '.join(claras)}."))
                    faltantes.append(f.clave)
                    ask(f.clave, "Hay más de una fecha límite.",
                        f"Se mencionan las fechas {' y '.join(claras)}. ¿Cuál es la fecha límite comprometida?")
                elif not claras and ambiguas:
                    issues.append(ValidationIssue(campo=f.clave, tipo="ambiguo", severidad="error",
                                                  mensaje=f"Fecha no explícita: «{ambiguas[0].valor}» ({ambiguas[0].nota})."))
                    faltantes.append(f.clave)
                    ask(f.clave, f"La fecha «{ambiguas[0].valor}» no es una fecha exacta.",
                        f"Indicaron «{ambiguas[0].valor}». ¿Cuál es la fecha exacta de entrega (día/mes/año)?")
                elif len(claras) == 1 and received:
                    d = date.fromisoformat(claras[0])
                    if d < received:
                        issues.append(ValidationIssue(campo=f.clave, tipo="fecha_incoherente", severidad="error",
                                                      mensaje="La fecha límite es anterior a la recepción de la solicitud."))
                        faltantes.append(f.clave)
                        ask(f.clave, "Fecha límite anterior a la fecha de recepción.")
            # Criterios no medibles (advertencia, no bloquea)
            if f.clave == "criterios_aceptacion":
                for e in els:
                    if not _MEASURABLE.search(norm(e.valor)):
                        issues.append(ValidationIssue(campo=f.clave, tipo="no_medible", severidad="advertencia",
                                                      mensaje=f"Criterio sin umbral verificable: «{e.valor[:80]}»."))
        decision = "preguntar" if any(q.critica for q in questions) else "lista_para_ficha"
        return ValidationOutput(issues=issues, preguntas=questions, faltantes_obligatorios=sorted(set(faltantes)),
                                decision=decision).model_dump()
