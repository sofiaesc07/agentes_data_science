from datetime import timedelta

import pytest

from src.models import utcnow
from src.services.impact_service import ImpactService, MeasurementIn


def run_case(c, make_request, sid, evaluation=True, demo=False, hours_ago=10):
    r = make_request(sid, is_evaluation=evaluation, is_demo=demo, received_at_utc=utcnow() - timedelta(hours=hours_ago))
    res = c.orchestrator.process_request(r.id, "coord")
    if res.proposal_ids:
        c.approvals.approve(res.proposal_ids[0], "coord")
    c.requests.approve_spec(r.id, c.requests.latest_spec(r.id).version, "coord", accept_pending=True)
    return r


def base(c, case, metric, value, real=True, evidence="hilo de correo anonimizado"):
    c.impact.add(MeasurementIn(case_id=case, metric=metric, value=value, is_real_data=real,
                               source_evidence=evidence), "t")


def test_16_impacto_ignora_demo_y_no_evaluacion(c, make_request):
    run_case(c, make_request, "SOL-01", evaluation=False)
    run_case(c, make_request, "SOL-07", evaluation=True, demo=True)
    rep = c.impact.compute()
    assert rep.status == "pendiente" and rep.n_cases == 0


def test_16b_linea_base_no_real_o_sin_evidencia_se_excluye(c, make_request):
    run_case(c, make_request, "SOL-01")
    base(c, "SOL-01", "tiempo_horas", 40, real=False)
    base(c, "SOL-01", "rondas_aclaracion", 3, evidence="")
    rep = c.impact.compute()
    t = next(s for s in rep.summaries if s.metric == "tiempo_horas")
    assert t.n == 0 and t.baseline_mean is None and rep.status == "insuficiente"
    motivos = " ".join(e["motivo"] for e in rep.excluded)
    assert "no marcada como medición real" in motivos and "sin evidencia" in motivos


def test_metricas_del_sistema_desde_bd(c, make_request):
    r = run_case(c, make_request, "SOL-01", hours_ago=10)
    base(c, "SOL-01", "tiempo_horas", 40)
    rep = c.impact.compute()
    row = rep.system_rows[0]
    assert row["case_id"] == "SOL-01" and 9.9 < row["tiempo_horas"] < 10.2
    assert row["rondas_aclaracion"] == 0 and row["cobertura_pct"] == 100.0
    assert row["pct_con_recordatorio"] == 100.0 and rep.calendar_conflicts == 0
    t = next(s for s in rep.summaries if s.metric == "tiempo_horas")
    assert t.baseline_mean == 40 and t.change_pct == pytest.approx((row["tiempo_horas"] - 40) / 40 * 100)
    assert t.met is True


def test_diez_casos_completo(c, make_request):
    for i in range(1, 11):
        run_case(c, make_request, f"SOL-{i:02d}")
    rep = c.impact.compute()
    assert rep.status == "completo" and rep.n_cases == 10
    cov = next(s for s in rep.summaries if s.metric == "cobertura_pct")
    assert 0 < cov.system_mean <= 100


def test_plantilla_csv_vacia():
    lines = ImpactService.template_csv().strip().splitlines()
    assert len(lines) == 11 and all(set(l) == {","} for l in lines[1:])


def test_import_csv(c):
    csv_txt = ("case_id,case_type,metric,value,person,measured_at_local,source_evidence,notes,is_real_data\n"
               "SOL-01,ventas,tiempo_horas,36,P1,2026-11-20T09:00,hilo correo #12,,true\n"
               "SOL-01,ventas,rondas_aclaracion,3,P1,,hilo correo #12,,true\n"
               "SOL-02,x,metrica_rara,1,P1,,ev,,true\n")
    ok, errors = c.impact.import_csv(csv_txt, "t")
    assert ok == 2 and len(errors) == 1
