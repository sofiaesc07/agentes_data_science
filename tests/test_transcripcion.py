"""Una grabación sin transcripción se convierte en texto antes de registrar la solicitud."""

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from src.agents.llm_adapter import LLMAdapter, LLMError
from src.api.main import create_app

H = {"X-User": "Coordinadora"}
AUDIO = "UklGRg" * 40


def _llm(settings, respuesta, llamadas=None):
    def transporte(url, headers, body):
        if llamadas is not None:
            llamadas.append((url, body))
        return respuesta

    s = replace(settings, llm_provider="openrouter", llm_api_key="sk-or-prueba", llm_model="m")
    return LLMAdapter(s, transport=transporte)


def test_transcribe_con_openrouter(settings):
    llamadas = []
    respuesta = {"text": " Reunión con Logística. ", "usage": {"seconds": 26.5, "cost": 0.00009}}

    out = _llm(settings, respuesta, llamadas).transcribe(AUDIO, "wav")

    assert out == {"text": "Reunión con Logística.", "seconds": 26.5, "cost": 0.00009}
    url, body = llamadas[0]
    assert url == "https://openrouter.ai/api/v1/audio/transcriptions"
    assert body["input_audio"] == {"data": AUDIO, "format": "wav"}
    assert body["model"] == "openai/whisper-large-v3-turbo"


def test_transcripcion_vacia_lanza_llmerror(settings):
    with pytest.raises(LLMError, match="vacía"):
        _llm(settings, {"text": "  "}).transcribe(AUDIO, "wav")


def test_api_transcribe_y_queda_en_la_bitacora(c, settings):
    c.orchestrator.llm = _llm(settings, {"text": "Necesitamos un reporte semanal.", "usage": {}})
    api = TestClient(create_app(c))

    r = api.post("/api/transcribe", json={"format": "wav", "data": AUDIO}, headers=H)

    assert r.status_code == 200
    assert r.json()["text"] == "Necesitamos un reporte semanal."
    assert any(x.action == "transcribir_audio" and x.outcome == "ok" for x in c.audit.list_runs())


def test_api_sin_llm_pide_pegar_el_texto(c):
    r = TestClient(create_app(c)).post(
        "/api/transcribe", json={"format": "wav", "data": AUDIO}, headers=H
    )

    assert r.status_code == 503
    assert "Pegue el texto a mano" in r.json()["detail"]


def test_api_rechaza_formato_no_soportado(c):
    r = TestClient(create_app(c)).post(
        "/api/transcribe", json={"format": "exe", "data": AUDIO}, headers=H
    )

    assert r.status_code == 422
