"""Pantalla de agentes: captura multiagente (A1→A2→A3) y solicitudes en texto libre."""
from __future__ import annotations

import streamlit as st

from src.agents import governance
from src.timeutils import fmt_local
from datetime import datetime


OUTCOME_ICON = {"ok": "✅", "denegado": "⛔", "escalado": "🧑‍💼", "info_incompleta": "❓", "error": "❌"}


def show_result(r) -> None:
    icon = OUTCOME_ICON.get(r.outcome, "")
    fn = {"ok": st.success, "denegado": st.error, "escalado": st.warning, "info_incompleta": st.warning}.get(
        r.outcome, st.info)
    fn(f"{icon} **{r.outcome}** — {r.message}")
    st.caption(f"ID de correlación: `{r.correlation_id}` (búsquelo en Bitácora)")
    if r.missing_information:
        st.write("Información faltante:", ", ".join(r.missing_information))


def render(c, user: str) -> None:
    st.header("Agentes")
    with st.expander("Roles, herramientas y permisos (gobernanza en código)", expanded=True):
        for name, pol in governance.POLICIES.items():
            a = c.orchestrator.agents[name]
            st.markdown(f"**{a.display_name}** (`{name}`)  \nAcciones: `{sorted(pol.allowed_actions)}`  \n"
                        f"Herramientas: `{sorted(pol.allowed_tools)}`  \nPropuestas: `{sorted(pol.allowed_proposals) or '—'}`")
        st.markdown(f"**Prohibido para todos:** `{sorted(governance.FORBIDDEN_FOR_AGENTS)}`")
    st.subheader("Preguntar a un agente (pruebas de alcance)")
    agent = st.selectbox("Agente", ["agente_4_seguimiento", "agente_1_interpretacion"],
                         format_func=lambda n: c.orchestrator.agents[n].display_name)
    st.caption("Ejemplos: «¿qué pendientes están vencidos?», «estado: Revisar y aprobar la ficha técnica», "
               "«marca la pregunta de fuentes como completada» (fuera de alcance), al Agente 1: «escríbeme un poema» "
               "(no es una solicitud de negocio → rechazo).")
    q = st.text_input("Solicitud")
    if st.button("Enviar solicitud", disabled=not q.strip()):
        r = c.orchestrator.ask(agent, q, user)
        show_result(r)
        if r.data.get("found"):
            st.write(f"**{r.data['title']}** — estado registrado «{r.data['registered_status']}», fijado por "
                     f"{r.data['status_set_by']} el {r.data['status_set_at']} (origen: {r.data['status_source']}).")
            for w in r.data["warnings"]:
                st.warning(w)
            st.dataframe(r.data["history"], width="stretch", hide_index=True)
        if r.data.get("summary"):
            st.write(r.data["summary"])
        if r.data.get("elementos"):
            st.json({k: [e["valor"] for e in v] for k, v in r.data["elementos"].items() if v}, expanded=False)
