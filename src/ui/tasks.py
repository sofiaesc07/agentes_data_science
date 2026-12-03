"""Pantalla de tareas: crear, editar, asignar, cambiar estado, comentar, ver historial."""
from __future__ import annotations

from datetime import time

import streamlit as st
from pydantic import ValidationError

from src.models import PRIORITIES, TASK_STATUSES
from src.repositories.tasks import ConcurrencyError
from src.schemas import StatusChange, TaskCreate, TaskEdit
from src.services.task_service import (ALLOWED_TRANSITIONS, InvalidTransitionError, UnauthorizedActorError,
                                       is_overdue)
from src.timeutils import fmt_local, local_to_utc, to_local
from src.ui.dashboard import tasks_df


def _due_inputs(prefix: str, default=None):
    has = st.checkbox("Tiene fecha límite", value=default is not None or prefix == "new", key=f"{prefix}_has")
    if not has:
        return None, True
    loc = to_local(default) if default else None
    c1, c2 = st.columns(2)
    d = c1.date_input("Fecha (GT)", value=loc.date() if loc else None, key=f"{prefix}_d", format="DD/MM/YYYY")
    t = c2.time_input("Hora (GT)", value=loc.time().replace(second=0, microsecond=0) if loc else time(17, 0),
                      key=f"{prefix}_t")
    return (local_to_utc(d, t) if d else None), False


def render(c, user: str) -> None:
    st.header("Pendientes")
    st.caption("Las preguntas se responden desde «Solicitudes» (paso 5). Aquí puede crear acciones manuales, cambiar estados con transición validada, comentar y ver el historial.")
    tab_list, tab_new, tab_edit = st.tabs(["Listado", "Nuevo pendiente (acción)", "Detalle / editar / estado"])

    with tab_list:
        f1, f2 = st.columns(2)
        sts = f1.multiselect("Estado", TASK_STATUSES, default=[])
        owner = f2.text_input("Responsable (exacto)")
        tasks = c.tasks.list_tasks(status=sts or None, owner=owner or None)
        if tasks:
            st.dataframe(tasks_df(tasks), width="stretch", hide_index=True)
        else:
            st.info("Sin pendientes con esos filtros.")

    with tab_new:
        with st.form("new_task", clear_on_submit=False):
            title = st.text_input("Título *")
            desc = st.text_area("Descripción")
            c1, c2 = st.columns(2)
            owner_new = c1.text_input("Responsable (dejar vacío si no se sabe — no se inventa)")
            prio = c2.selectbox("Prioridad", PRIORITIES, index=1)
            due, _ = _due_inputs("new")
            ok = st.form_submit_button("Crear pendiente", type="primary")
        if ok:
            try:
                t = c.tasks.create_task(TaskCreate(title=title, description=desc, owner=owner_new or None,
                                                   priority=prio, due_at_utc=due), user)
                st.success(f"Pendiente creado ({t.id[:8]}).")
                if not t.owner or not t.due_at_utc:
                    st.warning("Quedó con información incompleta; el Agente 4 lo señalará.")
            except ValidationError as e:
                st.error("Datos inválidos: " + "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()))
            except UnauthorizedActorError as e:
                st.error(str(e))

    with tab_edit:
        tasks = c.tasks.list_tasks()
        if not tasks:
            st.info("No hay pendientes.")
            return
        labels = {f"{t.title} · {t.status} · {t.id[:8]}": t.id for t in tasks}
        pre = st.session_state.get("selected_task")
        keys = list(labels)
        idx = next((i for i, k in enumerate(keys) if labels[k] == pre), 0)
        sel = st.selectbox("Pendiente", keys, index=idx)
        task_id = labels[sel]
        st.session_state["selected_task"] = task_id
        d = c.tasks.detail(task_id)  # siempre desde SQLite
        t = d.task
        m = st.columns(4)
        m[0].metric("Estado registrado", t.status)
        m[1].metric("Responsable", t.owner or "—")
        m[2].metric("Vence (GT)", fmt_local(t.due_at_utc, False))
        m[3].metric("Revisión", t.revision)
        if is_overdue(t):
            st.error("Vencida (propiedad calculada). El estado no se cambia automáticamente.")
        if not t.owner:
            st.warning("Sin responsable registrado.")
        st.caption(f"Origen: {t.source} · Creada {fmt_local(t.created_at_utc)} · Última revisión de seguimiento: "
                   f"{fmt_local(t.last_checked_at_utc)}")

        st.subheader("Cambiar estado")
        allowed = sorted(ALLOWED_TRANSITIONS[t.status])
        with st.form(f"status_{t.id}_{t.revision}"):
            new = st.selectbox("Nuevo estado (solo transiciones permitidas)", allowed)
            reason = st.text_input("Motivo / evidencia (obligatorio al bloquear, reabrir o reactivar)")
            go = st.form_submit_button("Guardar estado", type="primary")
        if go:
            try:
                c.tasks.change_status(t.id, t.revision, StatusChange(new_status=new, reason=reason), user)
                st.success(f"Estado actualizado: {t.status} → {new}")
                st.rerun()
            except (InvalidTransitionError, UnauthorizedActorError, ConcurrencyError) as e:
                st.error(str(e))

        st.subheader("Editar / asignar responsable")
        with st.form(f"edit_{t.id}_{t.revision}"):
            title = st.text_input("Título", t.title)
            desc = st.text_area("Descripción", t.description)
            c1, c2 = st.columns(2)
            owner_e = c1.text_input("Responsable", t.owner or "")
            prio = c2.selectbox("Prioridad", PRIORITIES, index=PRIORITIES.index(t.priority))
            due, cleared = _due_inputs(f"edit_{t.id}", t.due_at_utc)
            save = st.form_submit_button("Guardar cambios")
        if save:
            try:
                c.tasks.edit_task(t.id, t.revision, TaskEdit(
                    title=title, description=desc, owner=owner_e or None, clear_owner=not owner_e,
                    priority=prio, due_at_utc=due, clear_due=cleared), user)
                st.success("Cambios guardados.")
                st.rerun()
            except ConcurrencyError as e:
                st.error(str(e))
            except ValidationError as e:
                st.error(str(e))

        st.subheader("Comentarios")
        for cm in d.comments:
            st.markdown(f"**{cm.author}** · {fmt_local(cm.created_at_utc)}  \n{cm.body}")
        with st.form(f"comment_{t.id}", clear_on_submit=True):
            body = st.text_area("Nuevo comentario")
            if st.form_submit_button("Comentar"):
                try:
                    c.tasks.add_comment(t.id, user, body)
                    st.rerun()
                except (ValueError, UnauthorizedActorError) as e:
                    st.error(str(e))

        st.subheader("Historial de estados")
        st.dataframe([{"De": h.old_status or "—", "A": h.new_status, "Por": h.changed_by,
                       "Cuándo (GT)": fmt_local(h.changed_at_utc, False), "Origen": h.source, "Motivo": h.reason,
                       "Correlación": h.correlation_id[:8]} for h in d.history],
                     width="stretch", hide_index=True)
