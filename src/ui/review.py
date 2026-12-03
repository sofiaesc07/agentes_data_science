"""Revisión humana: aprobar o rechazar propuestas de los agentes."""
from __future__ import annotations

import json
from datetime import datetime, time

import streamlit as st

from src.repositories.tasks import TaskRepository
from src.services.approval_service import ProposalNotPendingError
from src.services.task_service import UnauthorizedActorError
from src.timeutils import fmt_local, local_to_utc, to_local

LABELS = {
    "registrar_pendientes": "Registrar pendientes con recordatorio", "programar_recordatorio": "Programar recordatorio",
    "reprogramar_recordatorio": "Reprogramar recordatorio",
    "solicitar_actualizacion_estado": "Solicitar actualización de estado", "solicitar_informacion": "Solicitar información",
}


def render(c, user: str) -> None:
    st.header("Revisión humana")
    st.caption("Ningún cambio propuesto por un agente se aplica sin su aprobación. Aprobar ejecuta la acción con "
               "usted como autor; rechazar no modifica nada.")
    with c.db.session() as s:
        repo = TaskRepository(s)
        pending = repo.proposals("pending")
        titles = {t.id: t.title for t in repo.list()}
    if not pending:
        st.success("No hay propuestas pendientes.")
    for p in pending:
        payload = json.loads(p.payload_json)
        with st.container(border=True):
            st.markdown(f"**{LABELS.get(p.action_type, p.action_type)}** · propuesto por `{p.agent}` · "
                        f"{fmt_local(p.requested_at)}")
            if p.task_id:
                st.write(f"Tarea: {titles.get(p.task_id, p.task_id[:8])}")
            st.caption(p.rationale)
            overrides: dict = {}
            if p.action_type == "registrar_pendientes":
                items = payload["items"]
                st.dataframe([{"Tipo": it["kind"], "Pendiente": it["title"],
                               "Plazo (GT)": fmt_local(datetime.fromisoformat(it["due_at_utc"]), False),
                               "Recordatorio (GT)": fmt_local(datetime.fromisoformat(it["reminder_utc"]), False)}
                              for it in items], width="stretch", hide_index=True)
                excl = st.multiselect("Excluir (no registrar)", list(range(len(items))), key=f"x_{p.id}",
                                      format_func=lambda i, items=items: items[i]["title"][:80])
                if excl:
                    overrides["excluir"] = excl
            elif p.action_type in ("programar_recordatorio", "reprogramar_recordatorio"):
                st.write(f"Nuevo recordatorio: {fmt_local(datetime.fromisoformat(payload['reminder_utc']))}"
                         + (f" · nuevo plazo: {fmt_local(datetime.fromisoformat(payload['new_due_utc']))}"
                            if payload.get("new_due_utc") else ""))
                if payload.get("motivo"):
                    st.caption(payload["motivo"])
            elif p.action_type in ("solicitar_actualizacion_estado", "solicitar_informacion"):
                st.write(payload.get("motivo") or payload.get("faltantes") or "")
                st.caption("Al aprobar se registra un comentario en la tarea; no se envía ninguna notificación externa "
                           "ni se cambia el estado.")
            else:
                st.json(payload, expanded=False)
            note = st.text_input("Nota (opcional)", key=f"n_{p.id}")
            b1, b2 = st.columns(2)
            if b1.button("Aprobar", key=f"a_{p.id}", type="primary"):
                try:
                    out = c.approvals.approve(p.id, user, overrides or None)
                    (st.success if out.ok else st.error)(out.message)
                    st.rerun()
                except (ProposalNotPendingError, UnauthorizedActorError, ValueError) as e:
                    st.error(str(e))
            if b2.button("Rechazar", key=f"r_{p.id}"):
                try:
                    c.approvals.reject(p.id, user, note)
                    st.rerun()
                except (ProposalNotPendingError, UnauthorizedActorError) as e:
                    st.error(str(e))

    with st.expander("Propuestas ya decididas"):
        with c.db.session() as s:
            done = [x for x in TaskRepository(s).proposals() if x.status != "pending"]
        st.dataframe([{"Tipo": LABELS.get(x.action_type, x.action_type), "Agente": x.agent, "Estado": x.status,
                       "Decidió": x.decided_by, "Cuándo (GT)": fmt_local(x.decided_at, False), "Nota": x.decision_note}
                      for x in done], width="stretch", hide_index=True)
