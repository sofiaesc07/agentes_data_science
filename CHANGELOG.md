# Changelog

## [1.0.0] — 2026-12-02 — Clarifica

### Agregado
- Marca **Clarifica** (nombre, logo y favicon). Se quitaron de la interfaz las etiquetas de demo, de pruebas y de
  modo/base de datos.
- **Google Calendar en modo cuenta de servicio**: los recordatorios aprobados se publican solos (autosync) y hay un
  botón «Sincronizar ahora» con conteo de sincronizados, pendientes y errores. Los IDs son deterministas, así que no se
  duplican eventos; solo se marca «sincronizado» con confirmación de Google.
- Soporte de **Postgres** (`DATABASE_URL=postgresql://…`) y migración aditiva de columnas.
- **Código de acceso** opcional (`APP_ACCESS_CODE`) con pantalla de ingreso.
- **Docker** (multi-stage Node → Python), `docker-compose.yml`, `.dockerignore` y CI en GitHub Actions (pytest, build
  del frontend e imagen).
- `ROADMAP.md`, `CONTRIBUTING.md` y `docs/DEPLOY.md`. Se renombró `scripts/seed_demo.py` → `scripts/cargar_ejemplos.py`.
- 112 pruebas.

## [0.3.0] — 2026-12-02 — Interfaz web profesional

### Agregado
- **API FastAPI** (`src/api/`) sobre los servicios existentes (sin duplicar lógica): proyectos, tareas, transiciones,
  comentarios, respuestas, rondas, propuestas, agentes, calendario/ICS, Google (estado honesto), bitácora/CSV,
  reportes, notificaciones y búsqueda. Sirve también el frontend compilado.
- **Frontend React + TypeScript + Vite** (`frontend/`) con Tailwind v4, componentes estilo shadcn/ui (Radix), Lucide,
  Recharts y dnd-kit: dashboard, proyectos, Kanban con drag & drop persistente, panel de detalle, agentes IA con
  aprobaciones, calendario mensual, reportes y bitácora. Modo claro/oscuro, responsive, Inter.
- Estado **en_revision** en la máquina de estados (columna «En revisión» del Kanban).
- Edición y cancelación de proyectos (`RequestService.update_meta`).
- `ReportsService`: estadísticas solo desde la base.
- 9 pruebas de API (104 en total). Capturas reales en `evidence/screenshots/` con `scripts/capture_web.py`.

### Se conserva
- Interfaz Streamlit (`app.py`), los agentes, la base, las integraciones y todas las pruebas anteriores.

## [0.2.0] — 2026-12-02 — Alineación con la propuesta entregada

### Cambiado
- Los agentes 1–3 provisionales se reemplazaron por los de la propuesta: **Interpretación, Validación y Especificación
  técnica**. Se pasan JSON con esquema Pydantic (`InterpretationOutput`, `ValidationOutput`, `SpecOutput`).
- El Agente 4 ahora recibe los pendientes de los agentes anteriores y los planifica en un **calendario propio**
  (horario hábil, sin traslapes). Además reprograma recordatorios de preguntas sin respuesta.
- Las «tareas» pasan a ser **pendientes** de una solicitud (preguntas y revisión de ficha).
- Impacto: las 4 métricas de la propuesta. El lado sistema se calcula desde la BD; la línea base se registra con
  evidencia.

### Agregado
- Plantilla `templates/ficha_requerimiento.yaml` (12 campos obligatorios, 3 opcionales).
- Catálogo de fuentes creíbles y detección de fuentes genéricas (retroalimentación del catedrático asistente).
- 10 solicitudes ficticias realistas en `data_samples/solicitudes/`.
- Solicitudes, versiones de ficha, rondas de aclaración, registro de respuestas, corrección y aprobación de la ficha,
  exportación .md/.yaml y .ics del calendario.
- 95 pruebas (antes 75).

### Eliminado
- Agentes provisionales de captura y priorización; propuestas de crear tarea y de cambiar prioridad.
- **Si probó la versión 0.1.0, borre `data/` antes de ejecutar (cambió el esquema).**

## [0.1.0] — 2026-12-02

### Fase A — Inspección
- Entradas disponibles: PDF Asignación 1 y PDF Asignaciones 2–3. **La propuesta original del equipo no se
  proporcionó**; agentes 1–3 quedan provisionales. Matriz en `docs/REQUIREMENTS_TRACEABILITY.md`.

### Fase B — Datos y estados
- SQLite + SQLAlchemy con 7 tablas y `schema_version`; timestamps UTC (rechaza fechas naive).
- Máquina de estados explícita, motivo obligatorio en bloqueo/reapertura/reactivación, historial con correlación.
- Concurrencia optimista por `revision`. Bitácora `agent_runs` con redacción de secretos y PII.

### Fase C — Agentes y gobernanza
- Políticas por agente (acciones, herramientas, propuestas), acciones prohibidas globales, filtro de inyección y de
  intención fuera de rol. Orquestador con deduplicación de propuestas.
- Agentes 1–3 provisionales (captura, validación, priorización). Adaptador LLM opcional con verificación.

### Fase D — Agente 4 y calendario
- Reglas deterministas: vencida, por vencer, información incompleta, bloqueada, sin actualización, calendario
  desactualizado; `last_checked_at_utc`.
- Revisión humana de propuestas. Exportación ICS (UID estable). Adaptador Google Calendar OAuth idempotente con
  manejo de 401/403/404/409/429 (probado con mock).

### Fase E — Interfaz
- 8 pantallas Streamlit en español. Corrección: botón «Cargar ejemplo» usaba asignación de estado no permitida por
  Streamlit; ahora usa callback.

### Fase F — Impacto y documentación
- Módulo de impacto que solo calcula con datos reales con evidencia; plantilla CSV vacía.
- README, guías Windows y Google, arquitectura Mermaid, costos, limitaciones, guion de demo, pitch, borrador de informe.

### Fase G — Verificación
- `pytest -q`: 75 pasadas en Python 3.13 y en un entorno limpio Python 3.11 instalado desde `requirements.txt`.
- App ejecutada en un servidor Streamlit real; capturas con Playwright (datos sintéticos).
- No se inicializó Git ni se hizo push (requiere decisión del propietario).
