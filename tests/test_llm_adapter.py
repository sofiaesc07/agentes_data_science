"""Adaptador LLM: OpenRouter usa la API de chat de OpenAI con su propia URL."""

from dataclasses import replace

import pytest

from src.agents.llm_adapter import LLMAdapter, LLMError


def _adaptador(settings, respuesta):
    llamadas = []

    def transporte(url, headers, body):
        llamadas.append((url, headers, body))
        return respuesta

    s = replace(
        settings,
        llm_provider="openrouter",
        llm_api_key="sk-or-prueba",
        llm_model="proveedor/modelo",
    )
    return LLMAdapter(s, transport=transporte), llamadas


def test_openrouter_envia_la_solicitud_de_chat(settings):
    respuesta = {
        "choices": [{"message": {"content": '{"elementos": []}'}}],
        "usage": {"prompt_tokens": 120, "completion_tokens": 8},
    }
    llm, llamadas = _adaptador(settings, respuesta)

    assert llm.complete("sistema", "solicitud") == '{"elementos": []}'
    url, headers, body = llamadas[0]
    assert url == "https://openrouter.ai/api/v1/chat/completions"
    assert headers["Authorization"] == "Bearer sk-or-prueba"
    assert body["model"] == "proveedor/modelo"
    assert body["messages"][0] == {"role": "system", "content": "sistema"}
    assert body["reasoning"] == {"enabled": False}
    assert llm.last_usage["prompt_tokens"] == 120


def test_openrouter_sin_texto_por_limite_de_tokens_lanza_llmerror(settings):
    respuesta = {"choices": [{"message": {"content": None}, "finish_reason": "length"}]}
    llm, _ = _adaptador(settings, respuesta)

    with pytest.raises(LLMError, match="finish_reason=length"):
        llm.complete("sistema", "solicitud")


def test_openrouter_con_error_en_la_respuesta_lanza_llmerror(settings):
    llm, _ = _adaptador(settings, {"error": {"code": 402, "message": "Insufficient credits"}})

    with pytest.raises(LLMError, match="KeyError"):
        llm.complete("sistema", "solicitud")


def test_corte_de_conexion_lanza_llmerror(settings):
    def transporte(url, headers, body):
        raise ConnectionResetError(10054, "conexión interrumpida por el host remoto")

    s = replace(settings, llm_provider="openrouter", llm_api_key="sk-or-prueba", llm_model="m")

    with pytest.raises(LLMError, match="ConnectionResetError"):
        LLMAdapter(s, transport=transporte).complete("sistema", "solicitud")
