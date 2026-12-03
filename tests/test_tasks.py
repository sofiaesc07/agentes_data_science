from datetime import timedelta

import pytest

from src.container import build_container
from src.repositories.tasks import ConcurrencyError
from src.schemas import StatusChange, TaskCreate, TaskEdit
from src.services.task_service import InvalidTransitionError, UnauthorizedActorError, is_overdue


def test_01_persistencia_tras_reiniciar_conexion(c, settings, make_task):
    t = make_task(title="Conciliar reporte de cartera")
    c.db.dispose()
    c2 = build_container(settings)  # nueva conexión/engine sobre el mismo archivo
    t2 = c2.tasks.get_task(t.id)
    assert t2.title == "Conciliar reporte de cartera"
    assert t2.status == "pendiente"
    assert t2.due_at_utc.tzinfo is not None


def test_02_flujo_pendiente_en_progreso_completada_con_historial(c, make_task):
    t = make_task()
    t = c.tasks.change_status(t.id, t.revision, StatusChange(new_status="en_progreso"), "ana.test")
    t = c.tasks.change_status(t.id, t.revision, StatusChange(new_status="completada", reason="entregado"), "ana.test")
    assert t.status == "completada" and t.completed_at_utc is not None
    hist = c.tasks.detail(t.id).history
    assert [(h.old_status, h.new_status) for h in hist] == [
        (None, "pendiente"), ("pendiente", "en_progreso"), ("en_progreso", "completada")]
    assert all(h.changed_by == "ana.test" and h.changed_at_utc and h.correlation_id for h in hist)


def test_03_transicion_invalida_rechazada_y_registrada(c, make_task):
    t = make_task()
    with pytest.raises(InvalidTransitionError):
        c.tasks.change_status(t.id, t.revision, StatusChange(new_status="completada"), "ana.test")
    assert c.tasks.get_task(t.id).status == "pendiente"
    denied = c.audit.list_runs(outcome="denegado")
    assert any("Transición no permitida" in r.output_summary for r in denied)


def test_reabrir_requiere_motivo(c, make_task):
    t = make_task()
    t = c.tasks.change_status(t.id, t.revision, StatusChange(new_status="en_progreso"), "u")
    t = c.tasks.change_status(t.id, t.revision, StatusChange(new_status="completada"), "u")
    with pytest.raises(InvalidTransitionError):
        c.tasks.change_status(t.id, t.revision, StatusChange(new_status="en_progreso"), "u")
    t = c.tasks.change_status(t.id, t.revision, StatusChange(new_status="en_progreso", reason="faltó anexo"), "u")
    assert t.completed_at_utc is None


def test_concurrencia_revision(c, make_task):
    t = make_task()
    c.tasks.edit_task(t.id, t.revision, TaskEdit(priority="alta"), "u1")
    with pytest.raises(ConcurrencyError):
        c.tasks.edit_task(t.id, t.revision, TaskEdit(priority="baja"), "u2")  # revisión vieja
    assert c.tasks.get_task(t.id).priority == "alta"


def test_agente_no_puede_cambiar_estado_directamente(c, make_task):
    t = make_task()
    with pytest.raises(UnauthorizedActorError):
        c.tasks.change_status(t.id, t.revision, StatusChange(new_status="en_progreso"), "agente_4_seguimiento")
    with pytest.raises(UnauthorizedActorError):
        c.tasks.change_status(t.id, t.revision, StatusChange(new_status="en_progreso"), "ana", source="calendario")
    assert c.tasks.get_task(t.id).status == "pendiente"


def test_14_dashboard_ve_cambios_tras_recargar(c, settings, make_task):
    t = make_task()
    c.tasks.change_status(t.id, t.revision, StatusChange(new_status="en_progreso"), "ana.test")
    fresh = build_container(settings)  # simula recarga del proceso/página
    from src.ui.dashboard import compute_kpis
    k = compute_kpis(fresh.tasks.list_tasks())
    assert k["en_progreso"] == 1 and k["pendiente"] == 0


def test_vencida_es_propiedad_calculada(c, make_task, now):
    t = make_task(due_in_hours=-1)
    assert is_overdue(t, now) and t.status == "pendiente"


def test_fecha_naive_rechazada():
    from datetime import datetime
    with pytest.raises(ValueError):
        TaskCreate(title="abc", due_at_utc=datetime(2026, 12, 1, 10, 0))


def test_comentarios(c, make_task):
    t = make_task()
    c.tasks.add_comment(t.id, "ana", "Avance 50%")
    assert c.tasks.detail(t.id).comments[0].body == "Avance 50%"
    with pytest.raises(ValueError):
        c.tasks.add_comment(t.id, "ana", "   ")
