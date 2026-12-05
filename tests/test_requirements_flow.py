"""Flujo de la propuesta: Interpretación → Validación → Especificación → Seguimiento + intervención humana."""
import json

import pytest

from src.domain.extraction import extract
from src.domain.sources import assess_source
from src.domain.template import load_template
from src.repositories.tasks import TaskRepository
from src.services import own_calendar
from tests.conftest import sample


def test_plantilla_yaml_valida():
    t = load_template()
    assert len(t.obligatorios) == 12 and "fuentes_datos" in t.claves


@pytest.mark.parametrize("texto,ok", [
    ("la tabla de facturación del ERP", True),
    ("el historial de tickets del CRM", True),
    ("el archivo mensual de metas por tienda en Excel", True),
    ("base de datos 1", False),
    ("la fuente X", False),
    ("los datos de siempre", False),
    ("el ERP", False),
])
def test_fuentes_creibles_vs_genericas(texto, ok):
    assert assess_source(texto)[0] is ok


def test_flujo_completo_json_entre_agentes_y_bitacora(c, make_request):
    r = make_request("SOL-01")
    res = c.orchestrator.process_request(r.id, "coord")
    assert res.outcome == "ok" and res.data["ficha"]["cobertura_pct"] == 100.0
    agents = [x.agent_name for x in c.audit.list_runs(correlation_id=res.correlation_id)]
    for a in ("agente_1_interpretacion", "agente_2_validacion", "agente_3_especificacion", "agente_4_seguimiento",
              "orquestador"):
        assert a in agents
    assert c.requests.get(r.id).status == "ficha_lista"
    assert c.requests.get(r.id).title.startswith("Tablero semanal")


def test_fuentes_genericas_generan_pregunta_y_no_cuentan(c, make_request):
    r = make_request("SOL-03")
    res = c.orchestrator.process_request(r.id, "coord")
    v = res.data["validacion"]
    q = next(q for q in v["preguntas"] if q["campo"] == "fuentes_datos")
    assert "base de datos 1" in q["pregunta"] and "ERP" in q["pregunta"]
    f = {x["clave"]: x for x in res.data["ficha"]["campos"]}
    assert f["fuentes_datos"]["estado"] == "por_aclarar"
    assert "fuentes_datos" in res.data["ficha"]["pendientes"]


def test_contradicciones_detectadas(c, make_request):
    r = make_request("SOL-04")
    v = c.orchestrator.process_request(r.id, "coord").data["validacion"]
    tipos = {(i["campo"], i["tipo"]) for i in v["issues"]}
    assert ("frecuencia_entrega", "contradiccion") in tipos and ("fecha_limite", "contradiccion") in tipos


def test_fechas_relativas_o_sin_anio_no_se_inventan(c, make_request):
    for sid in ("SOL-02", "SOL-06", "SOL-08"):
        r = make_request(sid)
        res = c.orchestrator.process_request(r.id, "coord")
        f = {x["clave"]: x for x in res.data["ficha"]["campos"]}
        assert f["fecha_limite"]["estado"] in ("por_aclarar", "pendiente"), sid
        assert any(q["campo"] == "fecha_limite" for q in res.data["validacion"]["preguntas"]), sid


def test_evidencia_literal_en_cada_elemento():
    text = sample("SOL-07")
    out = extract(text, load_template())
    for campo, els in out["elementos"].items():
        for e in els:
            assert e["evidencia"].strip()[:30] in text, (campo, e["evidencia"])


def test_nada_se_crea_sin_aprobacion(c, make_request):
    r = make_request("SOL-08")
    res = c.orchestrator.process_request(r.id, "coord")
    assert res.proposal_ids and c.tasks.list_tasks() == []
    with c.db.session() as s:
        assert own_calendar.scheduled_events(s) == []


def test_aprobacion_crea_pendientes_con_recordatorio_sin_conflictos(c, make_request):
    ids = []
    for sid in ("SOL-03", "SOL-08", "SOL-02"):
        r = make_request(sid)
        res = c.orchestrator.process_request(r.id, "coord")
        c.approvals.approve(res.proposal_ids[0], "coord")
        ids.append(r.id)
    tasks = c.tasks.list_tasks()
    with c.db.session() as s:
        evs = own_calendar.scheduled_events(s)
    assert {e.task_id for e in evs} == {t.id for t in tasks}  # 100 % con recordatorio
    assert own_calendar.find_conflicts(evs) == []
    assert all(own_calendar.is_business_slot(e.start_utc) for e in evs)


def test_ronda_respuesta_reproceso_y_aprobacion(c, make_request):
    r = make_request("SOL-03")
    res = c.orchestrator.process_request(r.id, "coord")
    c.approvals.approve(res.proposal_ids[0], "coord")
    preguntas = [t for t in c.requests.pendientes(r.id) if t.kind == "pregunta"]
    rd = c.requests.record_round(r.id, [t.id for t in preguntas], "coord")
    assert rd.number == 1 and "base de datos 1" in rd.message_text
    assert all(c.tasks.get_task(t.id).status == "en_progreso" for t in preguntas)
    answers = {
        "fuentes_datos": "tabla de cartera vencida del core de cobros, historial de pagos del ERP",
        "variables_requeridas": "código de cliente, días de mora, saldo, último pago",
        "periodo_analisis": "enero 2025 a noviembre 2026",
        "frecuencia_entrega": "semanal",
        "criterios_aceptacion": "el top 100 priorizado recupera al menos 20 % más que la lista actual",
    }
    for t in preguntas:
        done = c.requests.answer_question(t.id, answers[t.field_key], "coord")
        assert done.status == "completada" and done.answer
    with c.db.session() as s:
        assert all(e.status != "programado" for e in own_calendar.scheduled_events(s, include_all=True)
                   if e.task_id in {t.id for t in preguntas})
    res2 = c.orchestrator.process_request(r.id, "coord")
    assert res2.data["spec_version"] == 2 and res2.data["ficha"]["cobertura_pct"] == 100.0
    from src.repositories.tasks import ConcurrencyError
    with pytest.raises(ConcurrencyError):
        c.requests.approve_spec(r.id, 1, "coord")  # no es la última
    req = c.requests.approve_spec(r.id, 2, "coord")
    assert req.status == "aprobada" and not req.approved_with_pending
    rev = next(t for t in c.requests.pendientes(r.id) if t.kind == "revision_ficha")
    assert c.tasks.get_task(rev.id).status == "completada"


def test_respuesta_con_fuente_aun_generica_sigue_pendiente(c, make_request):
    r = make_request("SOL-03")
    res = c.orchestrator.process_request(r.id, "coord")
    c.approvals.approve(res.proposal_ids[0], "coord")
    q = next(t for t in c.requests.pendientes(r.id) if t.field_key == "fuentes_datos")
    c.requests.answer_question(q.id, "la base de datos 2", "coord")
    res2 = c.orchestrator.process_request(r.id, "coord")
    f = {x["clave"]: x for x in res2.data["ficha"]["campos"]}
    assert f["fuentes_datos"]["estado"] == "por_aclarar"


def test_aprobar_con_pendientes_requiere_confirmacion(c, make_request):
    r = make_request("SOL-08")
    c.orchestrator.process_request(r.id, "coord")
    with pytest.raises(ValueError):
        c.requests.approve_spec(r.id, 1, "coord")
    assert c.requests.approve_spec(r.id, 1, "coord", accept_pending=True).approved_with_pending


def test_reproceso_no_duplica_pendientes(c, make_request):
    r = make_request("SOL-03")
    res = c.orchestrator.process_request(r.id, "coord")
    c.approvals.approve(res.proposal_ids[0], "coord")
    n = len(c.tasks.list_tasks())
    res2 = c.orchestrator.process_request(r.id, "coord")
    assert res2.proposal_ids == [] and len(c.tasks.list_tasks()) == n


def test_ficha_markdown_y_yaml(c, make_request):
    import yaml
    from src.agents.agent_3 import spec_to_markdown
    r = make_request("SOL-03")
    c.orchestrator.process_request(r.id, "coord")
    spec = json.loads(c.requests.latest_spec(r.id).spec_json)
    md = spec_to_markdown(spec, "x")
    assert "POR ACLARAR" in md and "PENDIENTE" in md
    assert yaml.safe_load(yaml.safe_dump(spec, allow_unicode=True))["cobertura_pct"] == spec["cobertura_pct"]


def test_agente_4_reprograma_pregunta_vencida(c, make_request, now):
    from datetime import timedelta
    from src.schemas import TaskEdit
    r = make_request("SOL-03")
    res = c.orchestrator.process_request(r.id, "coord")
    c.approvals.approve(res.proposal_ids[0], "coord")
    q = next(t for t in c.requests.pendientes(r.id) if t.kind == "pregunta")
    c.tasks.edit_task(q.id, q.revision, TaskEdit(due_at_utc=now - timedelta(hours=3)), "coord")
    rep = c.orchestrator.tracking("coord")
    with c.db.session() as s:
        p = next(p for p in TaskRepository(s).proposals("pending") if p.action_type == "reprogramar_recordatorio")
    assert c.tasks.get_task(q.id).status == "pendiente"  # no cambia estado por sí solo
    out = c.approvals.approve(p.id, "coord")
    assert out.ok
    with c.db.session() as s:
        evs = [e for e in own_calendar.scheduled_events(s, include_all=True) if e.task_id == q.id]
        assert {e.status for e in evs} == {"cancelado", "programado"}
        assert own_calendar.find_conflicts(own_calendar.scheduled_events(s)) == []
    assert c.tasks.get_task(q.id).due_at_utc > now


def test_llm_alucinado_es_filtrado(c, settings, make_request):
    from dataclasses import replace
    from src.agents.llm_adapter import LLMAdapter
    s2 = replace(settings, llm_provider="anthropic", llm_api_key="sk-test-xxxxxxxxxxxx", llm_model="modelo-x")
    fake = {"content": [{"type": "text", "text": json.dumps({"elementos": [
        {"campo": "criterios_aceptacion", "valor": "precisión del 95 %", "evidencia": "precisión del 95 %"},
        {"campo": "fuentes_datos", "valor": "tabla de pagos del core", "evidencia": "tabla de pagos del core"},
        {"campo": "objetivo", "valor": "priorizar llamadas", "evidencia": "Queremos un modelo que priorice"},
        {"campo": "usuarios_finales", "valor": "equipo de cobros", "evidencia": "el equipo de cobros"}]})}]}
    enviados = []

    def transporte(url, h, b):
        enviados.append(b)
        return fake
    c.orchestrator.llm = LLMAdapter(s2, transport=transporte)
    r = make_request("SOL-03")
    res = c.orchestrator.process_request(r.id, "coord")
    interp = res.data["interpretacion"]
    assert interp["modo"] == "reglas+llm_verificado"
    vals = [e["valor"] for e in interp["elementos"]["criterios_aceptacion"] + interp["elementos"]["fuentes_datos"]]
    assert "precisión del 95 %" not in vals and "tabla de pagos del core" not in vals  # sin evidencia literal
    # Las reglas ya encontraron el objetivo: el LLM no lo duplica y solo completa lo que faltaba.
    assert all(e["metodo"] != "llm" for e in interp["elementos"]["objetivo"])
    assert [e["metodo"] for e in interp["elementos"]["usuarios_finales"]] == ["llm"]
    pedidos = enviados[0]["system"].split("plantilla: ")[1].split(". Responde")[0]
    assert "usuarios_finales" in pedidos and "objetivo" not in pedidos


def test_llm_falla_usa_reglas(c, settings, make_request):
    from dataclasses import replace
    from src.agents.llm_adapter import LLMAdapter
    s2 = replace(settings, llm_provider="openai", llm_api_key="sk-test-xxxxxxxxxxxx", llm_model="m")

    def boom(*a):
        raise TimeoutError()
    c.orchestrator.llm = LLMAdapter(s2, transport=boom)
    r = make_request("SOL-01")
    res = c.orchestrator.process_request(r.id, "coord")
    assert res.data["interpretacion"]["modo"] == "reglas (llm falló)" and res.data["ficha"]["cobertura_pct"] == 100.0
