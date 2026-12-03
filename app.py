"""Punto de entrada Streamlit.  Ejecutar:  py -m streamlit run app.py"""
from __future__ import annotations

import streamlit as st

from src.container import build_container
from src.ui import agents, audit, calendar, dashboard, impact, requests, review, tasks, tracking

st.set_page_config(page_title="Clarifica", page_icon="✅", layout="wide")


@st.cache_resource
def get_container():
    # Recurso compartido (engine SQLite). Los datos SIEMPRE se leen de la base en cada render.
    return build_container()


c = get_container()

PAGES = {
    "Dashboard": lambda u: dashboard.render(c),
    "Solicitudes": lambda u: requests.render(c, u),
    "Pendientes": lambda u: tasks.render(c, u),
    "Revisión humana": lambda u: review.render(c, u),
    "Seguimiento (Agente 4)": lambda u: tracking.render(c, u),
    "Calendario": lambda u: calendar.render(c, u),
    "Agentes": lambda u: agents.render(c, u),
    "Bitácora": lambda u: audit.render(c, u),
    "Impacto": lambda u: impact.render(c, u),
}

with st.sidebar:
    st.title("Clarifica")
    user = st.text_input("Usuario actual *", key="current_user",
                         help="Se registra como autor de cada cambio. Sin autenticación: ver docs/LIMITATIONS.md")
    page = st.radio("Navegación", list(PAGES))
    st.divider()
    st.caption(c.settings.mode_label)

if not user.strip():
    st.info("Escriba su nombre en «Usuario actual» (barra lateral) para registrar quién hace cada cambio.")
    if page != "Dashboard":
        st.stop()
    dashboard.render(c)
else:
    if user.strip().lower().startswith(("agente", "agent", "sistema", "llm")):
        st.error("Ese nombre está reservado para agentes. Use su nombre de persona.")
        st.stop()
    PAGES[page](user.strip())
