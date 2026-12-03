import json

from src.repositories.audit import redact
from src.schemas import AgentRequest


def test_04_auditoria_completa(c, make_task):
    make_task()
    r = c.orchestrator.tracking("coord")
    run = c.audit.list_runs(correlation_id=r.correlation_id)[0]
    assert run.agent_name == "agente_4_seguimiento" and run.action == "revisar_seguimiento"
    assert run.started_at.tzinfo is not None and run.finished_at >= run.started_at
    assert run.duration_ms is not None and run.outcome == "ok"
    tools = json.loads(run.tools_json)
    assert "governance.authorize_action" in tools and "reglas_vencimiento" in tools
    assert run.input_summary and run.output_summary


def test_redaccion_de_secretos_y_pii():
    s = redact("token=abc123 password: hunter2 correo ana.lopez@empresa.com tel 5555-1234 "
               "tarjeta 4111 1111 1111 1111 key sk-ABCDEFGHIJKLMNOP Bearer eyJhbGciOi")
    for bad in ("abc123", "hunter2", "ana.lopez@empresa.com", "5555-1234", "4111 1111", "sk-ABCDEF", "eyJhbG"):
        assert bad not in s, bad


def test_bitacora_redacta_entradas_de_agentes(c):
    c.orchestrator.ask("agente_1_interpretacion", "Necesitamos un reporte de ventas con la tabla de facturación del "
                       "ERP; escribir a juan.perez@empresa.com con token=XYZ999 para el 15/12/2026", "coord")
    blob = " ".join(r.input_summary + r.output_summary for r in c.audit.list_runs())
    assert "juan.perez@empresa.com" not in blob and "XYZ999" not in blob


def test_error_queda_en_bitacora(c, monkeypatch):
    agent = c.orchestrator.agents["agente_3_especificacion"]
    monkeypatch.setattr(agent, "run", lambda *a: (_ for _ in ()).throw(RuntimeError("falla simulada")))
    import pytest
    with pytest.raises(RuntimeError):
        c.orchestrator.run(AgentRequest(agent="agente_3_especificacion", action="generar_ficha", requested_by="u"))
    run = c.audit.list_runs(agent="agente_3_especificacion")[0]
    assert run.outcome == "error" and "falla simulada" in run.error_message
