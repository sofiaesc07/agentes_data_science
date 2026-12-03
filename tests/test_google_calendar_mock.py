from src.repositories.tasks import TaskRepository
from src.schemas import TaskEdit
from src.services.google_calendar import deterministic_event_id


def link(c, task_id):
    with c.db.session() as s:
        return TaskRepository(s).calendar_link(task_id, "google")


def test_10_doble_sincronizacion_no_duplica(c, make_task, fake_google):
    t = make_task()
    r1 = c.google.sync_task(t.id, "coord")
    r2 = c.google.sync_task(t.id, "coord")
    assert r1.ok and r2.ok
    assert len(fake_google.events) == 1
    assert fake_google.calls == ["insert", "patch"]
    assert link(c, t.id).event_id == deterministic_event_id(t.id)


def test_reintento_tras_insert_ambiguo_usa_patch(c, make_task, fake_google):
    """Si el insert llegó a Google pero no guardamos el id, el reintento recibe 409 y hace patch."""
    t = make_task()
    eid = deterministic_event_id(t.id)
    fake_google.events[eid] = {"id": eid}
    r = c.google.sync_task(t.id, "coord")
    assert r.ok and len(fake_google.events) == 1


def test_edicion_actualiza_evento(c, make_task, fake_google):
    t = make_task()
    c.google.sync_task(t.id, "coord")
    t2 = c.tasks.edit_task(t.id, t.revision, TaskEdit(title="Nuevo título"), "ana")
    rep = c.orchestrator.tracking("coord")
    assert any(f["kind"] == "calendario_desactualizado" for f in rep.data["findings"])
    c.google.sync_task(t.id, "coord")
    ev = fake_google.events[deterministic_event_id(t.id)]
    assert ev["summary"] == "[Tarea] Nuevo título" and link(c, t.id).last_synced_revision == t2.revision


def test_11_error_google_no_dice_sincronizado(c, make_task, fake_google):
    t = make_task()
    for code, expected in [(401, "requiere_reconexion"), (403, "error"), (429, "limite_tasa"), (500, "error")]:
        fake_google.fail_next = [code]
        r = c.google.sync_task(t.id, "coord")
        assert not r.ok and r.sync_status == expected
        assert link(c, t.id).sync_status == expected
        assert link(c, t.id).sync_status != "sincronizado"
    assert fake_google.events == {}
    assert any(x.outcome == "error" for x in c.audit.list_runs(agent="google_calendar"))


def test_evento_borrado_externamente_no_se_recrea_solo(c, make_task, fake_google):
    t = make_task()
    c.google.sync_task(t.id, "coord")
    fake_google.events.clear()  # alguien lo borró en Google
    r = c.google.sync_task(t.id, "coord")
    assert not r.ok and r.sync_status == "eliminado_externamente"
    r2 = c.google.sync_task(t.id, "coord")
    assert not r2.ok and fake_google.events == {}
    assert c.tasks.get_task(t.id).status == "pendiente"  # el calendario no cambia el estado
    r3 = c.google.recreate_event(t.id, "coord")  # reconciliación humana explícita
    assert r3.ok and len(fake_google.events) == 1


def test_cancelar_evento_requiere_confirmacion(c, make_task, fake_google):
    import pytest
    t = make_task()
    c.google.sync_task(t.id, "coord")
    with pytest.raises(PermissionError):
        c.google.cancel_event(t.id, "coord", confirmed=False)
    assert len(fake_google.events) == 1
    assert c.google.cancel_event(t.id, "coord", confirmed=True).ok and fake_google.events == {}


def test_sin_fecha_no_publica(c, make_task, fake_google):
    t = make_task(due_in_hours=None)
    r = c.google.sync_task(t.id, "coord")
    assert not r.ok and r.sync_status == "info_incompleta" and fake_google.calls == []


def test_respuesta_sin_id_no_es_exito(c, make_task, monkeypatch, fake_google):
    from tests.conftest import FakeEvents, _Req
    t = make_task()
    monkeypatch.setattr(FakeEvents, "insert", lambda self, calendarId, body: _Req(lambda: {}))
    r = c.google.sync_task(t.id, "coord")
    assert not r.ok and link(c, t.id).sync_status == "error"


def test_id_evento_base32hex():
    import re
    eid = deterministic_event_id("123e4567-e89b-12d3-a456-426614174000")
    assert re.fullmatch(r"[a-v0-9]{5,1024}", eid)
    assert re.fullmatch(r"[a-v0-9]{5,1024}", deterministic_event_id("123e4567-e89b-12d3-a456-426614174000", 3))


# ---------------- calendario propio → Google (cuenta de servicio / autosync)
def _approved_project(c, make_request):
    r = make_request("SOL-03")
    res = c.orchestrator.process_request(r.id, "coord")
    c.approvals.approve(res.proposal_ids[0], "coord")
    return r


def test_sync_calendario_propio_crea_y_es_idempotente(c, make_request, fake_google):
    _approved_project(c, make_request)
    out = c.google.sync_own_events("coord")
    assert out["created"] == 6 and out["errors"] == 0
    assert len(fake_google.events) == 6
    out2 = c.google.sync_own_events("coord")
    assert out2["created"] == 0 and out2["unchanged"] == 6 and len(fake_google.events) == 6


def test_respuesta_elimina_recordatorio_en_google(c, make_request, fake_google):
    r = _approved_project(c, make_request)
    c.google.sync_own_events("coord")
    q = next(t for t in c.requests.pendientes(r.id) if t.kind == "pregunta")
    c.requests.answer_question(q.id, "tabla de cartera del core de cobros", "coord")
    out = c.google.sync_own_events("coord")
    assert out["removed"] == 1 and len(fake_google.events) == 5
    assert c.tasks.get_task(q.id).status == "completada"  # el estado lo dio la respuesta, no Google


def test_error_de_permiso_no_marca_sincronizado(c, make_request, fake_google):
    from src.services import own_calendar
    _approved_project(c, make_request)
    fake_google.fail_next = [403]
    out = c.google.sync_own_events("coord")
    assert out["errors"] == 1 and "compártalo" in out["messages"][0]
    with c.db.session() as s:
        st = {e.google_sync_status for e in own_calendar.scheduled_events(s)}
    assert "sincronizado" not in st and "sin_permiso" in st


def test_autosync_por_api_tras_aprobacion(c, make_request, fake_google, monkeypatch):
    from dataclasses import replace
    from fastapi.testclient import TestClient
    from src.api.main import create_app
    c.settings = replace(c.settings, google_enabled=True, google_auth_mode="service_account")
    c.google.settings = c.settings
    api = TestClient(create_app(c))
    H = {"X-User": "coord"}
    r = make_request("SOL-08")
    res = api.post(f"/api/projects/{r.id}/process", headers=H).json()
    out = api.post(f"/api/proposals/{res['proposal_ids'][0]}/approve", json={}, headers=H).json()
    assert out["google"]["created"] == 9 and len(fake_google.events) == 9
    cal = api.get("/api/calendar").json()
    assert cal["google"]["connected"] and cal["google"]["synced"] == 9 and cal["google"]["pending"] == 0


def test_cuenta_de_servicio_sin_credenciales_no_conecta(settings, tmp_path):
    from dataclasses import replace
    from src.container import build_container
    s2 = replace(settings, google_enabled=True, google_auth_mode="service_account", google_service_account_json="",
                 google_service_account_file="")
    c2 = build_container(s2)
    assert c2.google.is_connected() is False
    assert c2.google.sync_own_events("x")["errors"] == -1


def test_migracion_agrega_columnas_nuevas(settings):
    from sqlalchemy import inspect, text
    from src.container import build_container
    c1 = build_container(settings)
    with c1.db.engine.begin() as conn:
        conn.execute(text("ALTER TABLE calendar_events DROP COLUMN google_event_id"))
    c1.db.dispose()
    c2 = build_container(settings)
    cols = {x["name"] for x in inspect(c2.db.engine).get_columns("calendar_events")}
    assert "google_event_id" in cols
