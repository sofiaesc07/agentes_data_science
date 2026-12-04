"""Lo que propone el LLM tiene que corresponder al campo, no solo tener una cita literal.

Los casos rechazados son los que devolvió anthropic/claude-haiku-5.5 con las solicitudes de ejemplo.
"""

import json
from dataclasses import replace

import pytest

from src.agents.llm_adapter import LLMAdapter
from src.domain.extraction import check_llm_value
from src.domain.template import load_template


def _campo(clave):
    return load_template().get(clave)


@pytest.mark.parametrize(
    ("clave", "valor", "evidencia"),
    [
        (
            "variables_requeridas",
            "base de datos 1 y la fuente X",
            "Pueden usar la base de datos 1 y la fuente X, ahí está todo.",
        ),
        (
            "variables_requeridas",
            "Historial de tickets del CRM",
            "Del historial de tickets del CRM y de la tabla de clientes activos del",
        ),
        (
            "periodo_analisis",
            "Listado mensual",
            "Nos sirve un listado mensual con el score de riesgo de cada cliente.",
        ),
        ("variables_requeridas", "Datos de ventas (según lo habitual)", "con los datos de siempre"),
        ("frecuencia_entrega", "Única entrega para la próxima semana", "para la próxima semana"),
        ("frecuencia_entrega", "entrega única", "Entrega: 15/01/2027."),
        ("prioridad", "Alta", "Lo necesitamos lo antes posible, el gerente está presionando."),
    ],
)
def test_rechaza_valores_que_no_corresponden_al_campo(clave, valor, evidencia):
    motivo, _, _ = check_llm_value(_campo(clave), valor, evidencia)
    assert motivo


@pytest.mark.parametrize(
    ("clave", "valor", "evidencia", "esperado", "verificado"),
    [
        ("frecuencia_entrega", "cada lunes", "actualizarse todos los lunes", "semanal", True),
        ("periodo_analisis", "6 meses", "Periodo: últimos 6 meses.", "6 meses", True),
        ("prioridad", "ALTA", "Para nosotros es prioridad alta.", "alta", True),
        (
            "fuentes_datos",
            "historial de tickets del CRM",
            "Del historial de tickets del CRM",
            "historial de tickets del CRM",
            True,
        ),
        (
            "variables_requeridas",
            "monto vendido",
            "Nos interesa ver el monto vendido.",
            "monto vendido",
            False,
        ),
        ("usuarios_finales", "equipo de cobros", "el equipo de cobros", "equipo de cobros", False),
    ],
)
def test_acepta_y_normaliza_valores_que_corresponden(clave, valor, evidencia, esperado, verificado):
    assert check_llm_value(_campo(clave), valor, evidencia) == (None, esperado, verificado)


def test_variable_que_es_fuente_queda_como_pregunta(c, settings, make_request):
    s = replace(settings, llm_provider="openrouter", llm_api_key="sk-or-prueba", llm_model="m")
    propuesta = {
        "campo": "variables_requeridas",
        "valor": "base de datos 1 y la fuente X",
        "evidencia": "Pueden usar la base de datos 1 y la fuente X",
    }
    respuesta = {"choices": [{"message": {"content": json.dumps({"elementos": [propuesta]})}}]}
    c.orchestrator.llm = LLMAdapter(s, transport=lambda url, h, b: respuesta)

    res = c.orchestrator.process_request(make_request("SOL-03").id, "coord")

    interp = res.data["interpretacion"]
    assert interp["elementos"]["variables_requeridas"] == []
    assert interp["descartados_llm"][0]["motivo"] == "es una fuente de datos, no una variable"
    assert "variables_requeridas" in [q["campo"] for q in res.data["validacion"]["preguntas"]]


def test_texto_libre_del_llm_se_confirma_y_no_cuenta_en_la_cobertura(c, settings, make_request):
    s = replace(settings, llm_provider="openrouter", llm_api_key="sk-or-prueba", llm_model="m")
    propuesta = {
        "campo": "criterios_aceptacion",
        "valor": "Listado mensual con el score de riesgo",
        "evidencia": "Nos sirve un listado mensual con el score de riesgo de cada cliente.",
    }
    respuesta = {"choices": [{"message": {"content": json.dumps({"elementos": [propuesta]})}}]}
    sin_llm = c.orchestrator.process_request(make_request("SOL-02", case_id="A").id, "coord").data
    c.orchestrator.llm = LLMAdapter(s, transport=lambda url, h, b: respuesta)

    res = c.orchestrator.process_request(make_request("SOL-02", case_id="B").id, "coord").data

    [el] = res["interpretacion"]["elementos"]["criterios_aceptacion"]
    assert el["ambiguo"]
    assert el["nota"] == "propuesta del LLM: confirmar"
    [q] = [q for q in res["validacion"]["preguntas"] if q["campo"] == "criterios_aceptacion"]
    assert "Listado mensual con el score de riesgo" in q["pregunta"]
    assert q["critica"]
    [campo] = [f for f in res["ficha"]["campos"] if f["clave"] == "criterios_aceptacion"]
    assert campo["estado"] == "por_aclarar"
    assert res["ficha"]["cobertura_pct"] == sin_llm["ficha"]["cobertura_pct"]


def test_propuesta_en_campo_opcional_no_genera_pregunta(c, settings, make_request):
    s = replace(settings, llm_provider="openrouter", llm_api_key="sk-or-prueba", llm_model="m")
    propuesta = {
        "campo": "usuarios_finales",
        "valor": "equipo de cobros",
        "evidencia": "el equipo de cobros",
    }
    respuesta = {"choices": [{"message": {"content": json.dumps({"elementos": [propuesta]})}}]}
    c.orchestrator.llm = LLMAdapter(s, transport=lambda url, h, b: respuesta)

    res = c.orchestrator.process_request(make_request("SOL-03").id, "coord").data

    assert "usuarios_finales" not in [q["campo"] for q in res["validacion"]["preguntas"]]
    [campo] = [f for f in res["ficha"]["campos"] if f["clave"] == "usuarios_finales"]
    assert campo["estado"] == "por_aclarar"
