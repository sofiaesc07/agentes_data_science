from datetime import date, datetime, timedelta, timezone

from src.repositories.tasks import TaskRepository
from src.schemas import StatusChange
from src.services import tracking_service
from src.timeutils import end_of_local_day_utc, fmt_local, local_date


def kinds_for(report, task_id):
    return {f["kind"] for f in report["findings"] if f["task_id"] == task_id}


def test_06_sin_responsable_marca_info_incompleta_sin_inventar(c, make_task):
    t = make_task(owner=None)
    r = c.orchestrator.tracking("coordinadora")
    assert "informacion_incompleta" in kinds_for(r.data, t.id)
    assert c.tasks.get_task(t.id).owner is None  # nadie inventó un nombre
    f = next(f for f in r.data["findings"] if f["task_id"] == t.id and f["kind"] == "informacion_incompleta")
    assert f["owner"] is None and "responsable" in f["message"]


def test_07_vencida_en_progreso_genera_sugerencia_no_cambio(c, make_task):
    t = make_task(due_in_hours=-5)
    t = c.tasks.change_status(t.id, t.revision, StatusChange(new_status="en_progreso"), "ana")
    r = c.orchestrator.tracking("coordinadora")
    assert "vencida" in kinds_for(r.data, t.id)
    after = c.tasks.get_task(t.id)
    assert after.status == "en_progreso" and after.revision == t.revision
    with c.db.session() as s:
        props = TaskRepository(s).proposals("pending")
    assert any(p.task_id == t.id and p.action_type == "solicitar_actualizacion_estado" for p in props)


def test_08_completada_vencida_no_genera_alerta(c, make_task):
    t = make_task(due_in_hours=-5)
    t = c.tasks.change_status(t.id, t.revision, StatusChange(new_status="en_progreso"), "ana")
    t = c.tasks.change_status(t.id, t.revision, StatusChange(new_status="completada"), "ana")
    r = c.orchestrator.tracking("coordinadora")
    assert kinds_for(r.data, t.id) == set()


def test_seguimiento_registra_last_checked_y_bitacora(c, make_task):
    t = make_task()
    r = c.orchestrator.tracking("coordinadora")
    assert c.tasks.get_task(t.id).last_checked_at_utc is not None
    run = c.audit.list_runs(agent="agente_4_seguimiento")[0]
    assert run.correlation_id == r.correlation_id and "sqlite.tasks.read" in run.tools_json


def test_sin_actualizacion_reciente_avisa_sin_confirmacion(c, make_task, now):
    t = make_task(due_in_hours=24 * 10)
    future = now + timedelta(days=5)
    with c.db.session() as s:
        rep = tracking_service.evaluate(s, future, c.settings)
    f = [x for x in rep.findings if x.task_id == t.id and x.kind == "sin_actualizacion"]
    assert f and "No se asume avance" in f[0].message


def test_consulta_estado_desde_historial(c, make_task):
    t = make_task(title="Cuadrar caja chica")
    c.tasks.change_status(t.id, t.revision, StatusChange(new_status="en_progreso"), "luis")
    r = c.orchestrator.ask("agente_4_seguimiento", "estado: Cuadrar caja chica", "coord")
    assert r.outcome == "ok" and r.data["registered_status"] == "en_progreso"
    assert r.data["status_set_by"] == "luis" and r.data["status_source"] == "usuario_ui"


def test_consulta_estado_inexistente_no_inventa(c):
    r = c.orchestrator.ask("agente_4_seguimiento", "estado: tarea que no existe", "coord")
    assert r.outcome == "info_incompleta" and "No encontré" in r.message


def test_13_zonas_horarias_limite_de_dia():
    # 31/12/2026 sin hora vence 23:59 Guatemala (UTC-6) = 01/01/2027 05:59 UTC
    due = end_of_local_day_utc(date(2026, 12, 31))
    assert due == datetime(2027, 1, 1, 5, 59, tzinfo=timezone.utc)
    assert local_date(due) == date(2026, 12, 31)
    assert fmt_local(due) == "31/12/2026 23:59 (GT)"
    # 02:00 UTC del 1 de dic es todavía 30 de nov en Guatemala
    assert local_date(datetime(2026, 12, 1, 2, 0, tzinfo=timezone.utc)) == date(2026, 11, 30)


def test_13b_vencimiento_compara_en_utc(c, make_task):
    t = make_task(due_in_hours=1)
    due = c.tasks.get_task(t.id).due_at_utc
    with c.db.session() as s:
        before = tracking_service.evaluate(s, due - timedelta(seconds=1), c.settings)
        after = tracking_service.evaluate(s, due + timedelta(seconds=1), c.settings)
    assert "vencida" not in {f.kind for f in before.findings if f.task_id == t.id}
    assert "vencida" in {f.kind for f in after.findings if f.task_id == t.id}
