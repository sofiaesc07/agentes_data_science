# Hoja de ruta: lo que falta

Estado al 2 de diciembre de 2026 (v1.0.0). Cada punto indica dónde tocar el código.

## Para la entrega del curso (antes del 6/12)
- [ ] **Medición de impacto real**: registrar SOL-01…SOL-10 como «Proyecto de evaluación», procesarlas, responder las
      preguntas y aprobar las fichas; luego cargar la línea base manual en *Reportes → Línea base*. La tabla de impacto
      se calcula sola.
- [ ] Probar la conexión real con Google Calendar siguiendo `docs/GOOGLE_CALENDAR.md` y guardar una captura.
- [ ] Completar los campos ⛔ de `docs/FINAL_REPORT_DRAFT.md` (integrantes, línea base, resultados, contribuciones,
      uso de IA).
- [ ] Renderizar `docs/architecture.mmd` en mermaid.live e insertarlo en el informe.
- [ ] Grabar el video de respaldo del pitch (`docs/DEMO_SCRIPT.md`).

## Producto
- [ ] **Leer solicitudes desde un correo** (Gmail API, solo lectura, con una etiqueta tipo «clarifica»). Crear un
      `src/services/mail_ingest.py` que convierta cada correo en `RequestService.create(...)`, más un endpoint
      `POST /api/ingest/gmail` y una tarea programada. Usar una cuenta del proyecto, nunca la corporativa.
- [ ] **Más tipos de solicitud y plantillas** (datos, modelos, front-end, negocio): agregar
      `templates/<tipo>.yaml` y un campo `tipo` en `requests`. `load_template(tipo)` ya acepta una ruta.
- [ ] **Más solicitudes de ejemplo** de banca (ficticias pero realistas) en `data_samples/solicitudes/`.
- [ ] **LLM real** en el Agente 1 (y opcionalmente en el 3): `LLM_PROVIDER`/`LLM_MODEL`/`LLM_API_KEY`, anonimizando
      antes de enviar. La verificación de evidencia literal ya existe (`agent_1.py::_llm`).
- [ ] **Usuarios y permisos**: reemplazar la cabecera `X-User` por autenticación real (OAuth de Google o un proveedor
      externo) en `src/api/main.py::user`.
- [ ] **Notificaciones** (correo o Slack) como otro adaptador que pase por aprobación humana.
- [ ] Feriados de Guatemala en el calendario propio (`own_calendar.is_business_slot`).
- [ ] Migraciones formales con Alembic (hoy: `create_all` + columnas aditivas en `db.py`).

## Técnico
- [ ] Pruebas del frontend (Vitest + Testing Library) y end-to-end (Playwright: `scripts/capture_web.py` es un buen
      punto de partida).
- [ ] Dividir el bundle de Recharts (aviso de tamaño en `npm run build`).
- [ ] Retirar la interfaz Streamlit (`app.py`, `src/ui/`) cuando ya no se necesite para el curso.
