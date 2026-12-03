"""Bitácora de ejecuciones (agent_runs) con filtros y exportación CSV redactada."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from src.timeutils import fmt_local


def runs_df(runs) -> pd.DataFrame:
    return pd.DataFrame([{
        "Inicio (UTC)": r.started_at.strftime("%Y-%m-%d %H:%M:%S"), "Inicio (GT)": fmt_local(r.started_at, False),
        "Agente": r.agent_name, "Acción": r.action, "Resultado": r.outcome,
        "Herramientas": ", ".join(json.loads(r.tools_json)), "Entrada (redactada)": r.input_summary,
        "Salida (redactada)": r.output_summary, "Duración ms": r.duration_ms, "Error": r.error_message or "",
        "Correlación": r.correlation_id,
    } for r in runs])


def render(c, user: str) -> None:
    st.header("Bitácora")
    st.caption("Cada ejecución guarda: correlación, timestamp UTC, agente, herramientas, entrada/salida resumidas y "
               "redactadas (sin contraseñas, tokens, correos ni números sensibles), duración y resultado.")
    c1, c2, c3 = st.columns(3)
    agents = ["(todos)", "agente_1_interpretacion", "agente_2_validacion", "agente_3_especificacion", "agente_4_seguimiento",
              "orquestador", "servicio_solicitudes", "servicio_tareas", "revision_humana", "calendario_ics", "google_calendar", "impacto"]
    ag = c1.selectbox("Agente / componente", agents)
    out = c2.selectbox("Resultado", ["(todos)", "ok", "denegado", "escalado", "info_incompleta", "error"])
    cid = c3.text_input("ID de correlación")
    runs = c.audit.list_runs(limit=1000, agent=None if ag == "(todos)" else ag,
                             outcome=None if out == "(todos)" else out, correlation_id=cid.strip() or None)
    df = runs_df(runs)
    st.write(f"{len(df)} registros")
    st.dataframe(df, width="stretch", hide_index=True)
    if not df.empty:
        st.download_button("Descargar CSV (redactado)", df.to_csv(index=False).encode("utf-8-sig"),
                           file_name="bitacora_redactada.csv", mime="text/csv")
