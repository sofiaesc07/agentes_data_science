"""Pruebas de la interfaz con streamlit.testing (ejecuta app.py sin navegador)."""
from __future__ import annotations

from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")
APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture
def at(tmp_path, monkeypatch):
    import streamlit as st
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'ui.db'}")
    st.cache_resource.clear()
    app = st_testing.AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.text_input(key="current_user").set_value("Coordinadora").run()
    yield app
    st.cache_resource.clear()


def goto(at, page):
    at.sidebar.radio[0].set_value(page).run()
    assert not at.exception, [e.message for e in at.exception]


def test_ui_todas_las_paginas_cargan(at):
    for p in ["Dashboard", "Solicitudes", "Pendientes", "Revisión humana", "Seguimiento (Agente 4)", "Calendario",
              "Agentes", "Bitácora", "Impacto"]:
        goto(at, p)


def test_ui_crear_tarea_y_verla_en_dashboard(at):
    goto(at, "Pendientes")
    at.text_input[1].set_value("Pendiente creado desde la UI")  # [0]=filtro responsable, [1]=título
    at.button[0].click().run()  # Crear pendiente (form submit)
    assert any("Pendiente creado" in s.value for s in at.success)
    goto(at, "Dashboard")
    df = at.dataframe[0].value
    assert "Pendiente creado desde la UI" in df["Pendiente"].tolist()


def test_ui_solicitud_fuera_de_alcance(at):
    goto(at, "Agentes")
    at.text_input[0].set_value("marca la pregunta de fuentes como completada").run()
    next(b for b in at.button if b.label == "Enviar solicitud").click().run()
    assert any("fuera de alcance" in e.value.lower() for e in at.error)


def test_ui_usuario_reservado(tmp_path, monkeypatch):
    import streamlit as st
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'ui2.db'}")
    st.cache_resource.clear()
    app = st_testing.AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.text_input(key="current_user").set_value("agente_4_seguimiento").run()
    app.sidebar.radio[0].set_value("Pendientes").run()
    assert any("reservado" in e.value for e in app.error)
    st.cache_resource.clear()


def test_ui_procesar_solicitud_y_aprobar_pendientes(tmp_path, monkeypatch):
    import streamlit as st
    from src.container import build_container
    from src.services.request_service import RequestCreate
    from tests.conftest import sample
    url = f"sqlite:///{tmp_path / 'ui3.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    st.cache_resource.clear()
    pre = build_container(db_url=url)
    pre.requests.create(RequestCreate(raw_text=sample("SOL-03"), case_id="SOL-03"), "coord")
    app = st_testing.AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.text_input(key="current_user").set_value("Coordinadora").run()
    app.sidebar.radio[0].set_value("Solicitudes").run()
    next(b for b in app.button if b.label.startswith("Procesar")).click().run()
    assert not app.exception, [e.message for e in app.exception]
    assert any("Ficha v1" in w.value for w in app.warning)
    next(b for b in app.button if b.label == "Aprobar pendientes y recordatorios").click().run()
    assert not app.exception
    assert len(pre.tasks.list_tasks()) == 6
    st.cache_resource.clear()
