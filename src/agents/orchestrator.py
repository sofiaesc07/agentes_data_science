"""Orquestador: aplica gobernanza, ejecuta agentes, registra bitácora y persiste propuestas.

Los agentes devuelven datos; el orquestador es el único que guarda propuestas
(previa autorización por tipo) y nunca ejecuta cambios sobre tareas o calendarios.
"""
from __future__ import annotations

import json
from datetime import datetime

from src.agents import governance
from src.agents.agent_1 import InterpretationAgent
from src.agents.agent_2 import RequirementValidationAgent
from src.agents.agent_3 import SpecAgent
from src.agents.agent_4_tracking import TrackingAgent
from src.agents.base import AgentContext, BaseAgent
from src.agents.governance import GovernanceError
from src.agents.llm_adapter import LLMAdapter
from src.config import Settings
from src.db import Database
from src.models import ProposedAction, utcnow
from src.repositories.audit import AuditRepository, new_correlation_id
from src.repositories.tasks import TaskRepository
from src.schemas import AgentRequest, AgentResult


class Orchestrator:
    def __init__(self, db: Database, audit: AuditRepository, settings: Settings, llm: LLMAdapter | None = None,
                 clock=utcnow, requests=None):
        self.requests = requests
        self.db = db
        self.audit = audit
        self.settings = settings
        self.llm = llm or LLMAdapter(settings)
        self.clock = clock
        self.agents: dict[str, BaseAgent] = {a.name: a for a in
                                             (InterpretationAgent(), RequirementValidationAgent(), SpecAgent(),
                                                              TrackingAgent())}

    # ------------------------------------------------------------------ núcleo
    def run(self, request: AgentRequest, correlation_id: str | None = None,
            now: datetime | None = None) -> AgentResult:
        cid = correlation_id or new_correlation_id()
        with self.audit.run(request.agent, request.action, {"by": request.requested_by, **request.payload}, cid) as rec:
            try:
                governance.authorize_action(request.agent, request.action)
                rec.use_tool("governance.authorize_action")
            except GovernanceError as e:
                rec.set("denegado", f"[{e.code}] {e}")
                return AgentResult(agent=request.agent, action=request.action, outcome="denegado",
                                   message=str(e), correlation_id=cid, data={"code": e.code})
            agent = self.agents[request.agent]
            ctx = AgentContext(self.db, self.settings, self.llm, now or self.clock(), cid, request.requested_by, rec)
            try:
                data = agent.run(request.action, request.payload, ctx)
            except GovernanceError as e:  # p. ej. herramienta no autorizada en tiempo de ejecución
                rec.set("denegado", f"[{e.code}] {e}")
                return AgentResult(agent=request.agent, action=request.action, outcome="denegado",
                                   message=str(e), correlation_id=cid, data={"code": e.code})
            proposal_ids = self._persist_proposals(agent.name, data.pop("proposals", []), cid)
            if request.action == "revisar_seguimiento":
                with self.db.session() as s:
                    TaskRepository(s).mark_checked(data.get("checked_task_ids", []), ctx.now)
            outcome, msg, missing = "ok", "Ejecución completada", []
            if request.action == "validar_requerimiento" and data.get("faltantes_obligatorios"):
                outcome, msg, missing = "info_incompleta", "Faltan datos obligatorios", data["faltantes_obligatorios"]
            if request.action == "consultar_estado" and not data.get("found"):
                outcome, msg = "info_incompleta", data.get("message", "")
                missing = ["task_id o título exacto"]
            rec.set(outcome, {k: v for k, v in data.items() if k not in ("findings", "checked_task_ids")} |
                    {"n_findings": len(data.get("findings", [])), "proposal_ids": proposal_ids})
            return AgentResult(agent=agent.name, action=request.action, outcome=outcome, message=msg,
                               correlation_id=cid, data=data, proposal_ids=proposal_ids, missing_information=missing)

    def _persist_proposals(self, agent: str, proposals: list[dict], cid: str) -> list[str]:
        ids: list[str] = []
        with self.db.session() as s:
            repo = TaskRepository(s)
            for p in proposals:
                governance.authorize_proposal(agent, p["action_type"])
                key = p.get("dedupe_key")
                if key and repo.pending_with_key(key):
                    continue  # ya hay una propuesta equivalente pendiente
                pa = repo.add_proposal(ProposedAction(
                    task_id=p.get("task_id"), agent=agent, action_type=p["action_type"],
                    payload_json=json.dumps(p.get("payload", {}), ensure_ascii=False, default=str),
                    rationale=p.get("rationale", ""), dedupe_key=key, correlation_id=cid))
                ids.append(pa.id)
        return ids

    # ------------------------------------------------------------ texto libre
    _A4_TRACKING_WORDS = ("vencid", "seguimiento", "pendientes", "atrasad", "por vencer", "revis", "alerta", "resumen",
                          "recordatorio")

    def ask(self, agent: str, text: str, requested_by: str) -> AgentResult:
        """Solicitud en lenguaje natural a un agente. Se filtra antes de interpretar."""
        cid = new_correlation_id()
        try:
            governance.screen_text(agent, text, check_intent=(agent != "agente_1_interpretacion"))
        except GovernanceError as e:
            self.audit.record(agent, "solicitud_texto_libre", "denegado", {"by": requested_by, "text": text},
                              f"[{e.code}] {e}", ["governance.screen_text"], cid)
            return AgentResult(agent=agent, action="solicitud_texto_libre", outcome="denegado", message=str(e),
                               correlation_id=cid, data={"code": e.code})
        n = governance.normalize(text)
        if agent == "agente_1_interpretacion":
            return self.run(AgentRequest(agent=agent, action="interpretar_solicitud", requested_by=requested_by,
                                         payload={"text": text}), cid)
        if agent == "agente_4_seguimiento":
            if any(w in n for w in self._A4_TRACKING_WORDS):
                return self.run(AgentRequest(agent=agent, action="revisar_seguimiento", requested_by=requested_by), cid)
            if "estado" in n or "como va" in n or "avance" in n:
                q = text.split(":", 1)[1].strip() if ":" in text else ""
                if not q:
                    self.audit.record(agent, "consultar_estado", "info_incompleta", {"text": text},
                                      "Falta indicar el pendiente", ["parser_intencion"], cid)
                    return AgentResult(agent=agent, action="consultar_estado", outcome="info_incompleta",
                                       message="¿De qué pendiente? Escriba: «estado: <título del pendiente>».",
                                       correlation_id=cid, missing_information=["título del pendiente"])
                return self.run(AgentRequest(agent=agent, action="consultar_estado", requested_by=requested_by,
                                             payload={"query": q}), cid)
        self.audit.record(agent, "solicitud_texto_libre", "escalado", {"text": text},
                          "No corresponde a ninguna acción autorizada; se escala a una persona", ["parser_intencion"], cid)
        return AgentResult(agent=agent, action="solicitud_texto_libre", outcome="escalado",
                           message="No reconozco esta solicitud dentro de mis funciones. Se registra y se escala a la "
                                   "persona coordinadora.", correlation_id=cid)

    # ----------------------------------------------------------------- flujo
    def process_request(self, request_id: str, requested_by: str) -> AgentResult:
        """Interpretación → Validación → Especificación → Seguimiento, pasando JSON entre agentes."""
        cid = new_correlation_id()
        req = self.requests.get(request_id)
        confirmed = self.requests.confirmed(request_id)
        try:
            governance.screen_text("agente_1_interpretacion", req.raw_text, check_intent=False)
        except GovernanceError as e:
            self.audit.record("agente_1_interpretacion", "interpretar_solicitud", "denegado",
                              {"by": requested_by, "request_id": request_id}, f"[{e.code}] {e}",
                              ["governance.screen_text"], cid)
            return AgentResult(agent="agente_1_interpretacion", action="interpretar_solicitud", outcome="denegado",
                               message=str(e), correlation_id=cid, data={"code": e.code})
        r1 = self.run(AgentRequest(agent="agente_1_interpretacion", action="interpretar_solicitud",
                                   requested_by=requested_by, payload={"text": req.raw_text}), cid)
        if r1.outcome != "ok":
            return r1
        r2 = self.run(AgentRequest(agent="agente_2_validacion", action="validar_requerimiento",
                                   requested_by=requested_by,
                                   payload={"interpretacion": r1.data, "confirmados": confirmed,
                                            "recibida_utc": req.received_at_utc.isoformat()}), cid)
        if r2.outcome == "denegado":
            return r2
        r3 = self.run(AgentRequest(agent="agente_3_especificacion", action="generar_ficha", requested_by=requested_by,
                                   payload={"interpretacion": r1.data, "validacion": r2.data,
                                            "confirmados": confirmed}), cid)
        if r3.outcome == "denegado":
            return r3
        spec = r3.data
        field = {f["clave"]: f for f in spec["campos"]}
        title = field["titulo"]["valor"] if field["titulo"]["estado"] in ("extraido", "confirmado") else None
        requester = field["solicitante"]["valor"] if field["solicitante"]["estado"] in ("extraido", "confirmado") else None
        sv = self.requests.save_spec(request_id, spec, spec["cobertura_pct"], spec["pendientes"], r2.data["issues"],
                                     cid, title, requester, bool(r2.data["preguntas"]))
        deadline = field["fecha_limite"]["valor"] if field["fecha_limite"]["estado"] in ("extraido", "confirmado") else None
        r4 = self.run(AgentRequest(agent="agente_4_seguimiento", action="planificar_seguimiento",
                                   requested_by=requested_by,
                                   payload={"request_id": request_id, "preguntas": r2.data["preguntas"],
                                            "fecha_limite": deadline if isinstance(deadline, str) else None,
                                            "spec_version": sv.version}), cid)
        outcome = "info_incompleta" if r2.data["preguntas"] else "ok"
        msg = (f"Ficha v{sv.version} generada · cobertura de obligatorios {spec['cobertura_pct']} % · "
               f"{len(r2.data['preguntas'])} preguntas · {len(r4.data.get('items', []))} pendientes propuestos con "
               "recordatorio (requieren aprobación).")
        self.audit.record("orquestador", "procesar_solicitud", outcome,
                          {"by": requested_by, "request_id": request_id, "case_id": req.case_id},
                          {"spec_version": sv.version, "cobertura": spec["cobertura_pct"],
                           "preguntas": len(r2.data["preguntas"]), "propuestas": r4.proposal_ids},
                          ["agente_1_interpretacion", "agente_2_validacion", "agente_3_especificacion",
                           "agente_4_seguimiento"], cid)
        return AgentResult(agent="orquestador", action="procesar_solicitud", outcome=outcome, message=msg,
                           correlation_id=cid,
                           data={"interpretacion": r1.data, "validacion": r2.data, "ficha": spec,
                                 "spec_version": sv.version, "plan": r4.data.get("items", [])},
                           proposal_ids=r4.proposal_ids, missing_information=r2.data["faltantes_obligatorios"])

    def tracking(self, requested_by: str, now: datetime | None = None) -> AgentResult:
        return self.run(AgentRequest(agent="agente_4_seguimiento", action="revisar_seguimiento",
                                     requested_by=requested_by), now=now)

    def read_reply(self, request_id: str, text: str, requested_by: str) -> AgentResult:
        return self.run(AgentRequest(agent="agente_4_seguimiento", action="leer_respuesta",
                                     requested_by=requested_by, payload={"request_id": request_id, "text": text}))
