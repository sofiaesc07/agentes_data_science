"""Impacto: las 4 métricas de la propuesta (sistema calculado desde la BD vs. línea base manual)."""
from __future__ import annotations

import pandas as pd
import streamlit as st
from pydantic import ValidationError

from src.models import METRICS
from src.services.impact_service import MIN_CASES, ImpactService, MeasurementIn
from src.timeutils import fmt_local, local_to_utc

LABEL = {"tiempo_horas": "Tiempo hasta ficha aprobada (h)", "rondas_aclaracion": "Rondas de aclaración",
         "cobertura_pct": "Cobertura de obligatorios v1 (%)", "recordatorios": "Pendientes con recordatorio (%)",
         "pendientes_sin_seguimiento": "Pendientes vencidos sin recordatorio (n)"}


def _f(v, d=1):
    return "—" if v is None else f"{v:.{d}f}"


def render(c, user: str) -> None:
    st.header("Impacto medido")
    st.info("Lado **sistema**: se calcula solo desde la base, con las solicitudes marcadas «de evaluación» y "
            "aprobadas. Lado **línea base**: el equipo registra la medición del proceso manual con evidencia. "
            f"Se requieren ≥ {MIN_CASES} casos. Según la retroalimentación del curso, las solicitudes pueden ser "
            "ficticias pero realistas; los tiempos y rondas deben medirse de verdad.")
    rep = c.impact.compute()
    (st.error if rep.status == "pendiente" else st.warning if rep.status == "insuficiente" else st.success)(rep.message)
    if rep.summaries:
        st.dataframe([{"Métrica": LABEL[s.metric], "Casos": s.n, "Línea base (promedio)": _f(s.baseline_mean),
                       "Sistema (promedio)": _f(s.system_mean), "Cambio %": _f(s.change_pct),
                       "Meta de la propuesta": s.target,
                       "¿Cumple?": "—" if s.met is None else ("Sí" if s.met else "No")} for s in rep.summaries],
                     width="stretch", hide_index=True)
        st.caption(f"Conflictos de horario en el calendario propio: {rep.calendar_conflicts}")
        st.dataframe(pd.DataFrame(rep.system_rows), width="stretch", hide_index=True)
    if rep.excluded:
        with st.expander(f"Excluidos del cálculo ({len(rep.excluded)})"):
            st.dataframe(pd.DataFrame(rep.excluded), width="stretch", hide_index=True)

    st.subheader("Registrar línea base (proceso manual)")
    with st.form("meas", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        case_id = c1.text_input("ID de caso * (igual al de la solicitud, p. ej. SOL-01)")
        metric = c2.selectbox("Métrica", METRICS, format_func=lambda m: LABEL[m])
        value = c3.number_input("Valor *", min_value=0.0, step=0.25)
        c1, c2 = st.columns(2)
        person = c1.text_input("Persona que midió (seudónimo)")
        d = c2.date_input("Fecha de medición (GT)", value=None, format="DD/MM/YYYY")
        evidence = st.text_input("Evidencia * (hilo de correo anonimizado, hoja de tiempos, captura)")
        notes = st.text_area("Cómo se midió / observaciones")
        real = st.checkbox("Declaro que es una medición REAL del proceso manual (no estimada ni inventada)")
        if st.form_submit_button("Guardar"):
            try:
                from datetime import time
                c.impact.add(MeasurementIn(case_id=case_id, metric=metric, value=value, person=person, method="manual",
                                           source_evidence=evidence, notes=notes, is_real_data=real,
                                           measured_at=local_to_utc(d, time(12, 0)) if d else None), user)
                st.success("Medición guardada.")
                st.rerun()
            except ValidationError as e:
                st.error("; ".join(f"{x['loc'][0]}: {x['msg']}" for x in e.errors()))

    c1, c2 = st.columns(2)
    c1.download_button("Plantilla CSV de línea base (10 filas vacías)", ImpactService.template_csv(),
                       "measurements_template.csv", "text/csv")
    up = c2.file_uploader("Importar CSV de línea base", type=["csv"])
    if up and st.button("Importar"):
        ok, errors = c.impact.import_csv(up.getvalue().decode("utf-8-sig"), user)
        st.success(f"{ok} filas importadas.")
        for e in errors:
            st.error(e)
    rows = c.impact.list()
    if rows:
        st.dataframe(pd.DataFrame([{"case_id": r.case_id, "métrica": r.metric, "valor": r.value, "real": r.is_real_data,
                                    "evidencia": r.source_evidence, "excluido": r.excluded,
                                    "medido (GT)": fmt_local(r.measured_at, False)} for r in rows]),
                     width="stretch", hide_index=True)
