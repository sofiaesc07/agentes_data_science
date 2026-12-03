"""Calendario PROPIO del sistema (+ exportación ICS) y Google Calendar opcional."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from src.repositories.tasks import TaskRepository
from src.services import own_calendar
from src.timeutils import fmt_local, to_local


def render(c, user: str) -> None:
    st.header("Calendario propio de seguimiento")
    st.caption("Los recordatorios los propone el Agente 4 y se crean solo tras aprobación humana. Horario hábil "
               "L–V 08:00–17:00 (GT), sin almuerzo 12–13, bloques de 15 min, sin traslapes. El calendario es una "
               "proyección: cambiarlo fuera de la app no cambia el estado de ningún pendiente.")
    with c.db.session() as s:
        events = own_calendar.scheduled_events(s, include_all=True)
        conflicts = own_calendar.find_conflicts(events)
        titles = {t.id: t for t in TaskRepository(s).list()}
    prog = [e for e in events if e.status == "programado"]
    m = st.columns(3)
    m[0].metric("Recordatorios programados", len(prog))
    m[1].metric("Conflictos de horario", len(conflicts))
    m[2].metric("Resueltos / cancelados", len(events) - len(prog))
    if conflicts:
        st.error("Hay recordatorios traslapados; revise «Seguimiento».")
    if events:
        df = pd.DataFrame([{"Día (GT)": to_local(e.start_utc).strftime("%a %d/%m/%Y"),
                            "Hora (GT)": f"{to_local(e.start_utc):%H:%M}–{to_local(e.end_utc):%H:%M}",
                            "Recordatorio": e.title, "Estado": e.status,
                            "Estado del pendiente": titles[e.task_id].status if e.task_id in titles else "—"}
                           for e in events])
        st.dataframe(df, width="stretch", hide_index=True)
        st.download_button("Descargar calendario (.ics) para importar en Google/Outlook",
                           own_calendar.build_calendar_ics(events), "calendario_seguimiento.ics", "text/calendar")
        st.caption("Importar el .ics es manual y no sincroniza cambios posteriores; vuelva a descargarlo si cambia.")
    else:
        st.info("Aún no hay recordatorios. Procese una solicitud y apruebe los pendientes propuestos.")

    st.subheader("Google Calendar (opcional)")
    if not c.settings.google_enabled:
        st.info("Desactivado (la propuesta usa un calendario propio por permisos corporativos). Para habilitarlo: "
                "GOOGLE_CALENDAR_ENABLED=true y docs/GOOGLE_CALENDAR.md.")
        return
    connected = c.google.is_connected()
    st.write("Estado:", "🟢 conectado (token local)" if connected else "⚪ no conectado")
    c1, c2 = st.columns(2)
    if not connected and c1.button("Conectar (abre el navegador para OAuth)"):
        try:
            c.google.connect()
            st.rerun()
        except Exception as e:  # noqa: BLE001
            st.error(f"No se pudo conectar: {e}")
    if connected and c2.button("Desconectar"):
        c.google.disconnect()
        st.rerun()
    tasks = [t for t in c.tasks.list_tasks(include_terminal=False) if t.due_at_utc]
    if not connected or not tasks:
        return
    labels = {f"{t.title[:80]} · {t.id[:8]}": t for t in tasks}
    sel = labels[st.selectbox("Pendiente a publicar como evento de plazo", list(labels))]
    with c.db.session() as s:
        link = TaskRepository(s).calendar_link(sel.id, "google")
    b1, b2, b3 = st.columns(3)
    if b1.button("Publicar / reintentar (idempotente)"):
        r = c.google.sync_task(sel.id, user)
        (st.success if r.ok else st.error)(r.message)
    if link and link.sync_status == "eliminado_externamente":
        st.warning("El evento fue borrado en Google. Decida: recrearlo o dejarlo sin evento.")
        if b2.button("Recrear evento"):
            r = c.google.recreate_event(sel.id, user)
            (st.success if r.ok else st.error)(r.message)
    if link and link.event_id and link.sync_status == "sincronizado":
        confirm = b3.checkbox("Confirmo eliminar el evento en Google")
        if b3.button("Eliminar evento", disabled=not confirm):
            r = c.google.cancel_event(sel.id, user, confirmed=confirm)
            (st.success if r.ok else st.error)(r.message)
        if b2.button("Verificar que el evento existe"):
            r = c.google.check_event_exists(sel.id)
            (st.success if r.ok else st.warning)(r.message)
    if link:
        st.caption(f"Sincronización: {link.sync_status} · {fmt_local(link.last_sync_at)} · {link.last_error or ''}")
