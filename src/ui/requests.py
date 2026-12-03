"""Solicitudes: registrar, procesar con los 4 agentes, aclarar, responder, corregir y aprobar la ficha."""
from __future__ import annotations

import json
from datetime import time

import streamlit as st
import yaml
from pydantic import ValidationError

from src.agents.agent_3 import spec_to_markdown
from src.config import BASE_DIR
from src.domain.template import load_template
from src.repositories.tasks import ConcurrencyError, NotFoundError, TaskRepository
from src.services.approval_service import ProposalNotPendingError
from src.services.request_service import RequestCreate
from src.services.task_service import InvalidTransitionError, UnauthorizedActorError
from src.timeutils import fmt_local, local_to_utc
from src.ui.agents import show_result

SAMPLES = BASE_DIR / "data_samples" / "solicitudes"
ESTADO_ICON = {"confirmado": "✅ confirmado", "extraido": "📝 extraído", "pendiente": "⏳ pendiente",
               "por_aclarar": "❓ por aclarar"}


def _new(c, user):
    samples = sorted(p.stem for p in SAMPLES.glob("*.txt"))
    src = st.radio("Origen del texto", ["Pegar texto", "Solicitud ficticia de ejemplo"], horizontal=True)
    default_text, default_case = "", ""
    if src == "Solicitud ficticia de ejemplo" and samples:
        pick = st.selectbox("Ejemplo (datos dummy realistas, empresa inventada)", samples)
        default_text, default_case = (SAMPLES / f"{pick}.txt").read_text(encoding="utf-8"), pick
    with st.form("new_req"):
        text = st.text_area("Solicitud (correo, transcripción o documento). Anonimice nombres, montos y clientes.",
                            value=default_text, height=260)
        c1, c2, c3 = st.columns(3)
        case_id = c1.text_input("ID de caso (p. ej., SOL-01)", value=default_case)
        channel = c2.selectbox("Canal", ["correo", "reunion", "documento"])
        evaluation = c3.checkbox("Solicitud de evaluación (cuenta para el impacto)", value=False,
                                 help="Márquela solo para las solicitudes del conjunto de medición.")
        d1, d2 = st.columns(2)
        d = d1.date_input("Fecha de recepción (GT)", value=None, format="DD/MM/YYYY",
                          help="Vacío = ahora. Se usa para medir el tiempo hasta la ficha aprobada.")
        t = d2.time_input("Hora de recepción (GT)", value=time(8, 0))
        ok = st.form_submit_button("Registrar solicitud", type="primary")
    if ok:
        try:
            r = c.requests.create(RequestCreate(raw_text=text, case_id=case_id or None, channel=channel,
                                                received_at_utc=local_to_utc(d, t) if d else None,
                                                is_evaluation=evaluation), user)
            st.session_state["selected_request"] = r.id
            st.success("Solicitud registrada. Vaya a la pestaña «Trabajar solicitud».")
        except (ValidationError, ValueError, UnauthorizedActorError) as e:
            st.error(str(e))


def _spec_table(spec: dict):
    st.dataframe([{"Campo": f["etiqueta"] + (" *" if f["obligatorio"] else ""), "Estado": ESTADO_ICON[f["estado"]],
                   "Valor": "; ".join(f["valor"]) if isinstance(f["valor"], list) else (f["valor"] or "—"),
                   "Nota / evidencia": f.get("nota") or f.get("evidencia", "")[:160]} for f in spec["campos"]],
                 width="stretch", hide_index=True)


def _work(c, user):
    reqs = c.requests.list()
    if not reqs:
        st.info("No hay solicitudes registradas.")
        return
    labels = {f"{r.case_id or r.id[:8]} · {r.title or '(sin título)'} · {r.status}": r.id for r in reqs}
    keys = list(labels)
    pre = st.session_state.get("selected_request")
    idx = next((i for i, k in enumerate(keys) if labels[k] == pre), 0)
    rid = labels[st.selectbox("Solicitud", keys, index=idx)]
    st.session_state["selected_request"] = rid
    r = c.requests.get(rid)
    spec_v = c.requests.latest_spec(rid)
    m = st.columns(5)
    m[0].metric("Estado", r.status)
    m[1].metric("Recibida (GT)", fmt_local(r.received_at_utc, False))
    m[2].metric("Cobertura última ficha", f"{spec_v.coverage_pct} %" if spec_v else "—")
    m[3].metric("Rondas de aclaración", len(c.requests.rounds(rid)))
    m[4].metric("Evaluación", "Sí" if r.is_evaluation else "No")
    with st.expander("Texto original de la solicitud"):
        st.text(r.raw_text)

    # 1. Procesar
    st.subheader("1 · Procesar con los agentes")
    st.caption("Interpretación → Validación → Especificación → Seguimiento. Los agentes se pasan JSON; nada se "
               "cierra sin su aprobación.")
    if st.button("Procesar / reprocesar con agentes", type="primary", disabled=r.status in ("aprobada", "cancelada")):
        res = c.orchestrator.process_request(rid, user)
        st.session_state[f"last_proc_{rid}"] = res.model_dump()
        st.rerun()
    res = st.session_state.get(f"last_proc_{rid}")
    if res:
        from src.schemas import AgentResult
        show_result(AgentResult(**res))
        v = res["data"].get("validacion", {})
        for iss in v.get("issues", []):
            (st.error if iss["severidad"] == "error" else st.warning)(f"{iss['campo']}: {iss['mensaje']}")

    # 2. Ficha
    if spec_v:
        st.subheader(f"2 · Ficha técnica v{spec_v.version}" + (" (aprobada)" if spec_v.approved else " (borrador)"))
        spec = json.loads(spec_v.spec_json)
        _spec_table(spec)
        d1, d2 = st.columns(2)
        d1.download_button("Descargar ficha (.md)", spec_to_markdown(spec, r.title), f"ficha_{r.case_id or rid[:8]}.md")
        d2.download_button("Descargar ficha (.yaml)", yaml.safe_dump(spec, allow_unicode=True, sort_keys=False),
                           f"ficha_{r.case_id or rid[:8]}.yaml")

    # 3. Pendientes y propuesta del Agente 4
    st.subheader("3 · Pendientes y recordatorios (Agente 4)")
    with c.db.session() as s:
        props = [p for p in TaskRepository(s).proposals("pending")
                 if p.action_type == "registrar_pendientes" and json.loads(p.payload_json).get("request_id") == rid]
    for p in props:
        items = json.loads(p.payload_json)["items"]
        st.info(f"El Agente 4 propone {len(items)} pendientes, cada uno con recordatorio en el calendario propio:")
        st.dataframe([{"Tipo": it["kind"], "Pendiente": it["title"], "Plazo (GT)": fmt_local(_dt(it["due_at_utc"]), False),
                       "Recordatorio (GT)": fmt_local(_dt(it["reminder_utc"]), False)} for it in items],
                     width="stretch", hide_index=True)
        b1, b2 = st.columns(2)
        if b1.button("Aprobar pendientes y recordatorios", key=f"ap_{p.id}", type="primary"):
            try:
                out = c.approvals.approve(p.id, user)
                (st.success if out.ok else st.error)(out.message)
                st.rerun()
            except (ProposalNotPendingError, UnauthorizedActorError) as e:
                st.error(str(e))
        if b2.button("Rechazar propuesta", key=f"rj_{p.id}"):
            c.approvals.reject(p.id, user, "rechazada desde Solicitudes")
            st.rerun()
    tasks = c.requests.pendientes(rid)
    if tasks:
        st.dataframe([{"Pendiente": t.title, "Tipo": t.kind, "Estado": t.status,
                       "Plazo (GT)": fmt_local(t.due_at_utc, False), "Respuesta": t.answer or ""} for t in tasks],
                     width="stretch", hide_index=True)

    # 4. Ronda de aclaración
    open_q = [t for t in tasks if t.kind == "pregunta" and t.status == "pendiente"]
    if open_q:
        st.subheader("4 · Registrar ronda de aclaración")
        st.caption("El sistema no envía correos: copie el mensaje, envíelo usted y registre la ronda. Así el Agente 4 "
                   "sabe que las preguntas están «en progreso».")
        sel = st.multiselect("Preguntas incluidas en la ronda", [t.id for t in open_q], default=[t.id for t in open_q],
                             format_func=lambda i: next(t.title for t in open_q if t.id == i))
        if st.button("Registrar ronda enviada", disabled=not sel):
            try:
                rd = c.requests.record_round(rid, sel, user)
                st.session_state[f"round_msg_{rid}"] = rd.message_text
                st.rerun()
            except (ValueError, InvalidTransitionError, ConcurrencyError) as e:
                st.error(str(e))
    if st.session_state.get(f"round_msg_{rid}"):
        st.text_area("Mensaje para el solicitante (copiar y enviar)", st.session_state[f"round_msg_{rid}"], height=180)

    # 5. Respuestas
    waiting = [t for t in tasks if t.kind == "pregunta" and t.status in ("pendiente", "en_progreso")]
    if waiting:
        st.subheader("5 · Registrar respuestas del solicitante")
        for t in waiting:
            with st.form(f"ans_{t.id}"):
                st.markdown(f"**{t.title}** · estado `{t.status}`")
                a = st.text_area("Respuesta recibida", key=f"a_{t.id}")
                if st.form_submit_button("Guardar respuesta"):
                    try:
                        c.requests.answer_question(t.id, a, user)
                        st.success("Respuesta registrada; el campo queda confirmado. Reprocese para actualizar la ficha.")
                        st.rerun()
                    except (ValueError, InvalidTransitionError, ConcurrencyError) as e:
                        st.error(str(e))

    # 6. Corregir y aprobar
    if spec_v and r.status != "aprobada":
        st.subheader("6 · Revisar, corregir y aprobar la ficha")
        spec = json.loads(spec_v.spec_json)
        with st.form(f"edit_spec_{spec_v.id}"):
            st.caption("Lo que usted escriba aquí queda como «confirmado por persona». Listas: un elemento por línea.")
            edits = {}
            for f in spec["campos"]:
                cur = "\n".join(f["valor"]) if isinstance(f["valor"], list) else (f["valor"] or "")
                edits[f["clave"]] = (st.text_area(f["etiqueta"] + (" *" if f["obligatorio"] else ""), cur,
                                                  key=f"e_{spec_v.id}_{f['clave']}", height=68), cur)
            save = st.form_submit_button("Guardar correcciones y regenerar ficha")
        if save:
            template = load_template()
            changed = 0
            for k, (new, old) in edits.items():
                if new.strip() and new.strip() != old.strip():
                    val = [x.strip() for x in new.splitlines() if x.strip()] \
                        if template.get(k).tipo in ("lista", "lista_fuentes") else new.strip()
                    c.requests.confirm_field(rid, k, val, user)
                    changed += 1
            if changed:
                res = c.orchestrator.process_request(rid, user)
                st.session_state[f"last_proc_{rid}"] = res.model_dump()
            st.rerun()
        accept = st.checkbox("Aprobar aunque queden campos obligatorios pendientes (quedará registrado)")
        if st.button(f"Aprobar ficha v{spec_v.version}", type="primary"):
            try:
                c.requests.approve_spec(rid, spec_v.version, user, accept_pending=accept)
                st.success("Ficha aprobada.")
                st.rerun()
            except (ValueError, ConcurrencyError, NotFoundError) as e:
                st.error(str(e))
    elif r.status == "aprobada":
        st.success(f"Ficha aprobada por {r.approved_by} el {fmt_local(r.approved_at_utc)}"
                   + (" (con pendientes)" if r.approved_with_pending else "") + ".")


def _dt(iso: str):
    from datetime import datetime
    return datetime.fromisoformat(iso)


def render(c, user: str) -> None:
    st.header("Solicitudes de negocio → ficha técnica")
    t1, t2 = st.tabs(["Trabajar solicitud", "Nueva solicitud"])
    with t1:
        _work(c, user)
    with t2:
        _new(c, user)
