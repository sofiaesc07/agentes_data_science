"""Seguimiento (Agente 4): revisión activa, hallazgos y respuestas a la retroalimentación docente."""
from __future__ import annotations

import streamlit as st

from src.timeutils import fmt_local

SEV = {"alta": "🔴", "media": "🟠", "baja": "🟡"}


def render(c, user: str) -> None:
    st.header("Seguimiento — Agente 4")
    with st.expander("¿Cómo funciona? (respuesta a la retroalimentación del profesor)", expanded=False):
        st.markdown("""
**¿Cómo se entera del estado de un pendiente?** Solo de SQLite. El estado lo registra una persona en la app:
*registrar ronda enviada* → `en_progreso`; *registrar respuesta del solicitante* → `completada` (con la respuesta como
evidencia); *aprobar ficha* → revisión completada. El agente **nunca** deduce que algo se resolvió por una fecha, por un
evento del calendario ni por falta de noticias.

**¿Cómo hace seguimiento?** (1) Al procesar una solicitud, recibe las preguntas del Agente 2 y los campos pendientes
del Agente 3 y propone un pendiente por cada uno, con plazo y recordatorio. (2) Con *Actualizar seguimiento* (o
`scripts/run_tracking.py` programado en Windows) revisa vencidos, pendientes sin recordatorio, sin actualización y
conflictos de horario, y propone reprogramar recordatorios.

**¿Cómo integra el calendario?** Usa un **calendario propio** (tabla en SQLite, como dice la propuesta) con horario hábil
y sin traslapes; se exporta a `.ics` para Google/Outlook. Google Calendar directo es opcional (OAuth). El calendario es una
proyección: no es fuente de estado.
""")
    if st.button("🔄 Actualizar seguimiento", type="primary"):
        r = c.orchestrator.tracking(user)
        st.session_state["last_tracking"] = r.model_dump()
    r = st.session_state.get("last_tracking")
    if not r:
        st.info("Pulse «Actualizar seguimiento» para que el Agente 4 revise la base de datos.")
        return
    d = r["data"]
    st.success(d["summary"])
    st.caption(f"Correlación `{r['correlation_id']}` · {len(r['proposal_ids'])} propuestas nuevas para revisión humana "
               f"(las duplicadas no se repiten).")
    if not d["findings"]:
        st.write("Sin hallazgos.")
        return
    kinds = sorted({f["kind"] for f in d["findings"]})
    sel = st.multiselect("Filtrar por tipo", kinds, default=kinds)
    for f in d["findings"]:
        if f["kind"] not in sel:
            continue
        with st.container(border=True):
            st.markdown(f"{SEV[f['severity']]} **{f['kind'].replace('_', ' ')}** — {f['title']}  \n"
                        f"Estado registrado: `{f['status']}` · Responsable: {f['owner'] or '⚠ sin responsable'}")
            st.write(f["message"])
            st.caption("Recomendación: " + f["recommendation"])
