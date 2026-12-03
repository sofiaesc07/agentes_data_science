"""AGENTE 3 — Especificación técnica (según la propuesta).

Genera la ficha (objetivos, variables requeridas, entregables, criterios de aceptación, etc.)
a partir de la plantilla .yaml. Los elementos no confirmados quedan señalados como pendientes.
Entrada: InterpretationOutput + ValidationOutput + confirmados. Salida: SpecOutput (JSON).
El orquestador guarda la salida como BORRADOR; solo una persona la aprueba.
"""
from __future__ import annotations

from pydantic import ValidationError

from src.agents.base import AgentContext, BaseAgent
from src.agents.governance import GovernanceError
from src.domain.template import load_template
from src.schemas import InterpretationOutput, SpecField, SpecOutput, ValidationOutput


def coverage(fields: list[SpecField]) -> tuple[float, list[str]]:
    oblig = [f for f in fields if f.obligatorio]
    ok = [f for f in oblig if f.estado in ("confirmado", "extraido")]
    pend = [f.clave for f in oblig if f.estado not in ("confirmado", "extraido")]
    return (round(100 * len(ok) / len(oblig), 1) if oblig else 100.0), pend


class SpecAgent(BaseAgent):
    name = "agente_3_especificacion"
    display_name = "Agente 3 — Especificación técnica"
    system_prompt = (
        "Eres el Agente de especificación técnica. Llenas la plantilla .yaml de la ficha con los elementos "
        "identificados y confirmados. Lo no confirmado queda marcado como pendiente; nunca rellenas con supuestos."
    )

    def run(self, action: str, payload: dict, ctx: AgentContext) -> dict:
        try:
            interp = InterpretationOutput.model_validate(payload["interpretacion"])
            valid = ValidationOutput.model_validate(payload["validacion"])
        except (ValidationError, KeyError) as e:
            raise GovernanceError(f"Entrada inválida para especificación ({e.__class__.__name__})", "entrada_invalida")
        confirmed: dict = payload.get("confirmados", {}) or {}
        template = load_template()
        self.use_tool(ctx, "plantilla_yaml")
        problem_fields = {i.campo for i in valid.issues if i.severidad == "error"}
        fields: list[SpecField] = []
        for f in template.campos:
            conf = confirmed.get(f.clave)
            els = interp.elementos.get(f.clave, [])
            lista = f.tipo in ("lista", "lista_fuentes")
            if conf and f.clave not in problem_fields:
                fields.append(SpecField(clave=f.clave, etiqueta=f.etiqueta, obligatorio=f.obligatorio,
                                        valor=conf["valor"], estado="confirmado",
                                        evidencia=f"Confirmado por {conf.get('por')} ({conf.get('origen')})"))
                continue
            if conf:  # confirmado pero con problema (p. ej., fuente confirmada aún genérica)
                fields.append(SpecField(clave=f.clave, etiqueta=f.etiqueta, obligatorio=f.obligatorio,
                                        valor=conf["valor"], estado="por_aclarar",
                                        nota="; ".join(i.mensaje for i in valid.issues if i.campo == f.clave)[:400]))
                continue
            if not els:
                fields.append(SpecField(clave=f.clave, etiqueta=f.etiqueta, obligatorio=f.obligatorio, valor=None,
                                        estado="pendiente", nota="No aparece en la solicitud."))
                continue
            usable = [e for e in els if not e.ambiguo] or els
            if lista:
                valor: str | list[str] = [e.valor for e in usable]
            else:
                valor = usable[0].valor
            estado = "por_aclarar" if f.clave in problem_fields else "extraido"
            nota = "; ".join(i.mensaje for i in valid.issues if i.campo == f.clave)[:400]
            fields.append(SpecField(clave=f.clave, etiqueta=f.etiqueta, obligatorio=f.obligatorio, valor=valor,
                                    estado=estado, evidencia=" | ".join(e.evidencia for e in usable)[:600], nota=nota))
        cov, pend = coverage(fields)
        return SpecOutput(plantilla=template.nombre, plantilla_version=template.version, campos=fields,
                          cobertura_pct=cov, pendientes=pend).model_dump()


def spec_to_markdown(spec: dict, title: str = "") -> str:
    lines = [f"# Ficha técnica — {title or 'requerimiento'}", "",
             f"Plantilla: {spec['plantilla']} v{spec['plantilla_version']} · Cobertura de obligatorios: "
             f"{spec['cobertura_pct']} %", ""]
    for f in spec["campos"]:
        v = f["valor"]
        v = "\n".join(f"  - {x}" for x in v) if isinstance(v, list) else (v or "—")
        mark = {"confirmado": "✅", "extraido": "📝", "pendiente": "⏳ PENDIENTE", "por_aclarar": "❓ POR ACLARAR"}[f["estado"]]
        lines.append(f"**{f['etiqueta']}**{' *' if f['obligatorio'] else ''} — {mark}")
        lines.append(v if v.startswith("  -") else f"  {v}")
        if f.get("nota"):
            lines.append(f"  _Nota: {f['nota']}_")
        lines.append("")
    lines.append("\\* obligatorio")
    return "\n".join(lines)
