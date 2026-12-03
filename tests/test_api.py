"""Pruebas de la API REST (FastAPI) sobre los servicios existentes."""
import pytest
from fastapi.testclient import TestClient

from src.api.main import create_app
from tests.conftest import sample

H = {"X-User": "Coordinadora"}


@pytest.fixture
def api(c):
    return TestClient(create_app(c))


def _project(api, sid="SOL-03"):
    r = api.post("/api/projects", json={"raw_text": sample(sid), "case_id": sid}, headers=H)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_requiere_usuario(api):
    assert api.post("/api/projects", json={"raw_text": sample("SOL-01")}).status_code == 400


def test_flujo_proyecto_completo_por_api(api):
    pid = _project(api)
    res = api.post(f"/api/projects/{pid}/process", headers=H).json()
    assert res["outcome"] == "info_incompleta" and res["proposal_ids"]
    assert api.get("/api/tasks").json() == []  # nada sin aprobación
    ok = api.post(f"/api/proposals/{res['proposal_ids'][0]}/approve", json={}, headers=H).json()
    assert ok["ok"]
    det = api.get(f"/api/projects/{pid}").json()
    assert det["specs"][0]["coverage_pct"] == 58.3 and len(det["tasks"]) == 6 and len(det["events"]) == 6
    q = [t for t in det["tasks"] if t["kind"] == "pregunta"]
    rd = api.post(f"/api/projects/{pid}/rounds", json={"task_ids": [t["id"] for t in q]}, headers=H).json()
    assert rd["number"] == 1
    t = api.post(f"/api/tasks/{q[0]['id']}/answer", json={"answer": "tabla de cartera del core de cobros"},
                 headers=H).json()
    assert t["status"] == "completada"
    assert api.get("/api/projects/" + pid + "/spec.md").status_code == 200


def test_kanban_transiciones(api, make_task):
    t = make_task(owner="Ana")
    r = api.post(f"/api/tasks/{t.id}/status", json={"new_status": "completada", "revision": t.revision}, headers=H)
    assert r.status_code == 409 and "no permitida" in r.json()["detail"]
    r = api.post(f"/api/tasks/{t.id}/status", json={"new_status": "en_progreso", "revision": t.revision}, headers=H)
    assert r.status_code == 200
    t2 = r.json()
    r = api.post(f"/api/tasks/{t.id}/status", json={"new_status": "en_revision", "revision": t2["revision"]}, headers=H)
    assert r.json()["status"] == "en_revision"
    # revisión vieja → conflicto
    r = api.post(f"/api/tasks/{t.id}/status", json={"new_status": "completada", "revision": t2["revision"]}, headers=H)
    assert r.status_code == 409
    hist = api.get(f"/api/tasks/{t.id}").json()["history"]
    assert [h["to"] for h in hist] == ["pendiente", "en_progreso", "en_revision"]


def test_pregunta_no_se_completa_arrastrando(api):
    pid = _project(api)
    res = api.post(f"/api/projects/{pid}/process", headers=H).json()
    api.post(f"/api/proposals/{res['proposal_ids'][0]}/approve", json={}, headers=H)
    q = next(t for t in api.get("/api/tasks").json() if t["kind"] == "pregunta")
    r = api.post(f"/api/tasks/{q['id']}/status", json={"new_status": "en_progreso", "revision": q["revision"]}, headers=H)
    r = api.post(f"/api/tasks/{q['id']}/status", json={"new_status": "completada", "revision": r.json()["revision"]},
                 headers=H)
    assert r.status_code == 409 and "respuesta" in r.json()["detail"]


def test_agente_4_ve_cambio_del_kanban(api, make_task):
    t = make_task(owner="Ana", due_in_hours=-2)
    api.post(f"/api/tasks/{t.id}/status", json={"new_status": "en_progreso", "revision": t.revision}, headers=H)
    rep = api.post("/api/agents/tracking", headers=H).json()
    f = next(f for f in rep["data"]["findings"] if f["task_id"] == t.id and f["kind"] == "vencida")
    assert f["status"] == "en_progreso"


def test_dashboard_reportes_y_bitacora_reales(api, make_task):
    make_task(owner=None)
    d = api.get("/api/dashboard").json()
    assert d["tasks_pending"] == 1 and d["projects_total"] == 0
    rp = api.get("/api/reports").json()
    assert rp["tasks_total"] == 1 and rp["impact"]["status"] == "pendiente"
    assert api.get("/api/audit").json()
    assert api.get("/api/audit.csv").status_code == 200


def test_agentes_y_rechazo(api):
    a = api.get("/api/agents").json()
    assert [x["name"] for x in a["agents"]] == ["agente_1_interpretacion", "agente_2_validacion",
                                                 "agente_3_especificacion", "agente_4_seguimiento"]
    r = api.post("/api/agents/ask", json={"agent": "agente_4_seguimiento", "text": "marca todo como completado"},
                 headers=H).json()
    assert r["outcome"] == "denegado"


def test_google_no_configurado_no_simula(api, make_task):
    t = make_task()
    r = api.post(f"/api/calendar/google/sync/{t.id}", headers=H)
    assert r.status_code == 409 and "no está configurado" in r.json()["detail"]
    cal = api.get("/api/calendar").json()
    assert cal["google"]["enabled"] is False
    assert api.get("/api/calendar.ics").status_code == 200


def test_404(api):
    assert api.get("/api/projects/no-existe").status_code == 404
    assert api.get("/api/tasks/no-existe").status_code == 404


def test_codigo_de_acceso(c):
    from dataclasses import replace
    c.settings = replace(c.settings, app_access_code="clave-123")
    api = TestClient(create_app(c))
    assert api.get("/api/auth/status").json()["required"] is True
    assert api.get("/api/dashboard").status_code == 401
    assert api.post("/api/auth/check", json={"code": "mala"}).status_code == 401
    assert api.post("/api/auth/check", json={"code": "clave-123"}).status_code == 200
    assert api.get("/api/dashboard", headers={"X-Access-Code": "clave-123"}).status_code == 200
    assert api.get("/api/calendar.ics?access=clave-123").status_code == 200
    assert api.get("/api/health").status_code == 200


def test_url_postgres_normalizada():
    from src.db import normalize_url
    assert normalize_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_url("sqlite:///data/app.db") == "sqlite:///data/app.db"
