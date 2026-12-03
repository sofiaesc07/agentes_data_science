"""Dashboard: KPIs leídos de SQLite en cada render (no de session_state)."""
from __future__ import annotations

import pandas as pd

from src.models import TASK_STATUSES, utcnow
from src.services.task_service import is_overdue
from src.timeutils import fmt_local


def compute_kpis(tasks) -> dict:
    now = utcnow()
    k = {s: 0 for s in TASK_STATUSES}
    for t in tasks:
        k[t.status] += 1
    k["total"] = len(tasks)
    k["vencidas"] = sum(is_overdue(t, now) for t in tasks)
    k["sin_responsable"] = sum(1 for t in tasks if not t.owner and t.status not in ("completada", "cancelada"))
    k["sin_fecha"] = sum(1 for t in tasks if not t.due_at_utc and t.status not in ("completada", "cancelada"))
    return k


def tasks_df(tasks) -> pd.DataFrame:
    now = utcnow()
    return pd.DataFrame([{
        "Pendiente": t.title, "Tipo": getattr(t, "kind", "accion"), "Responsable": t.owner or "⚠ sin responsable", "Estado": t.status,
        "Vencida": "Sí" if is_overdue(t, now) else "", "Prioridad": t.priority,
        "Vence (GT)": fmt_local(t.due_at_utc, False) if t.due_at_utc else "⚠ sin fecha",
        "Actualizada (GT)": fmt_local(t.updated_at_utc, False), "Rev.": t.revision, "ID": t.id[:8],
    } for t in tasks])


def render(c) -> None:
    import streamlit as st

    st.header("Dashboard")
    reqs = c.requests.list()
    st.subheader("Solicitudes")
    cols = st.columns(4)
    cols[0].metric("Registradas", len(reqs))
    cols[1].metric("En aclaración", sum(r.status == "en_aclaracion" for r in reqs))
    cols[2].metric("Ficha lista (por aprobar)", sum(r.status == "ficha_lista" for r in reqs))
    cols[3].metric("Aprobadas", sum(r.status == "aprobada" for r in reqs))
    st.subheader("Pendientes de seguimiento")
    tasks = c.tasks.list_tasks()
    k = compute_kpis(tasks)
    cols = st.columns(4)
    cols[0].metric("Abiertas", k["pendiente"] + k["en_progreso"] + k["bloqueada"])
    cols[1].metric("Vencidas (calculado)", k["vencidas"])
    cols[2].metric("Bloqueadas", k["bloqueada"])
    cols[3].metric("Completadas", k["completada"])
    cols = st.columns(4)
    cols[0].metric("Pendientes", k["pendiente"])
    cols[1].metric("En progreso", k["en_progreso"])
    cols[2].metric("Sin responsable", k["sin_responsable"])
    cols[3].metric("Sin fecha", k["sin_fecha"])
    st.caption("«Vencida» no es un estado: se calcula comparando la fecha límite (UTC) con la hora actual, "
               "solo para pendientes no terminados. Fechas mostradas en hora de Guatemala.")
    if not tasks:
        st.info("No hay pendientes. Registre y procese una solicitud en «Solicitudes».")
        return
    from src.repositories.tasks import TaskRepository
    with c.db.session() as s:
        pending = len(TaskRepository(s).proposals("pending"))
    if pending:
        st.warning(f"{pending} propuestas de agentes esperan revisión humana (pantalla «Revisión humana»).")
    st.dataframe(tasks_df(tasks), width="stretch", hide_index=True)
