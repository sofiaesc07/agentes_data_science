# Arquitectura

Fuente del diagrama: [`architecture.mmd`](architecture.mmd) (Mermaid; GitHub lo muestra al abrir el archivo). El
documento final del curso trae la versión en LaTeX.

## Flujo (propuesta, sección 4)

1. La persona registra la solicitud (texto, canal, fecha y hora de recepción; marca si es de evaluación).
2. **Procesar** → el orquestador filtra inyecciones y ejecuta en secuencia, con un mismo ID de correlación:
   - **Agente 1 · Interpretación** (`src/agents/agent_1.py`, `src/domain/extraction.py`): identifica los elementos de
     la plantilla, cada uno con evidencia literal. Rechaza textos que no son solicitudes.
   - **Agente 2 · Validación** (`agent_2.py`): compara con los obligatorios de `templates/ficha_requerimiento.yaml`,
     evalúa fuentes con `src/domain/sources.py`, detecta contradicciones y redacta preguntas.
   - **Agente 3 · Especificación** (`agent_3.py`): llena la ficha con el estado de cada campo y calcula la cobertura.
     El orquestador la guarda como **borrador** versionado (`spec_versions`).
   - **Agente 4 · Seguimiento** (`agent_4_tracking.py`): propone pendientes con plazo y recordatorio en el
     calendario propio (`src/services/own_calendar.py`), sin duplicar pendientes abiertos.
3. **Revisión humana**: la persona aprueba (o excluye) los pendientes; recién entonces se crean `tasks` y
   `calendar_events`.
4. La persona **registra la ronda de aclaración** que envió (el sistema genera el texto, pero no lo envía) y luego las
   **respuestas**. Cada respuesta completa el pendiente, confirma el campo y marca su recordatorio como resuelto.
5. **Reprocesar** → nueva versión de la ficha con lo confirmado.
6. La persona **corrige y aprueba** la ficha. Puede aprobarla con pendientes, pero debe marcarlo y queda registrado.

## Estados de los pendientes

```
pendiente  → en_progreso | bloqueada* | cancelada
en_progreso→ completada | bloqueada* | pendiente | cancelada
bloqueada  → en_progreso | pendiente | cancelada
completada → en_progreso*  ·  cancelada → pendiente*        (* requiere motivo)
```
«Vencido» no es un estado: es `due_at_utc < ahora` con estado no terminal. Solo personas (`usuario_ui`,
`aprobacion_humana`) o un futuro `conector_autenticado` pueden cambiar estados. `TaskService` rechaza actores cuyo
nombre empiece por «agente», «sistema» o «llm».

## Calendario propio

- Horario hábil L–V 08:00–17:00 (America/Guatemala), sin 12:00–13:00, bloques de 15 min. No contempla feriados.
- `find_slot` busca el primer bloque libre. `create_event` vuelve a comprobarlo al aprobar y, si el horario ya se
  ocupó, toma el siguiente. Así no hay traslapes.
- Plazo de respuesta: 2 días hábiles desde la recepción (o desde hoy), sin pasar de la víspera de la fecha límite.
  Recordatorio: el día anterior al plazo, desde las 09:00.
- Exportación `.ics` de todo el calendario (UID estable por evento, SEQUENCE incrementado al resolver/cancelar).

## Datos (SQLite, `src/models.py`)

`requests`, `spec_versions`, `clarification_rounds`, `tasks` (pendientes), `task_status_history`, `task_comments`,
`calendar_events`, `calendar_links` (Google opcional), `proposed_actions`, `agent_runs` (bitácora), `measurements`
(línea base), `schema_version`. Timestamps en UTC; la interfaz muestra la hora de Guatemala.

## Stack y costo

Python 3.12, FastAPI, React, SQLite/SQLAlchemy, Pydantic, PyYAML, icalendar, pandas, pytest. LLM por OpenRouter
(`anthropic/claude-haiku-5.5`). Contenedores con Podman o Docker Compose; OpenShift opcional. Opcionales: proveedor LLM
por HTTP y Google Calendar API. Costo: ver [COST_MODEL.md](COST_MODEL.md).

## Capas de la interfaz (v0.3.0)

```
React (frontend/src)  ──fetch /api/*──▶  FastAPI (src/api/main.py)  ──▶  servicios existentes  ──▶  SQLite
 páginas · shadcn/ui · dnd-kit           validación HTTP, X-User         RequestService, TaskService,
 TanStack Query (caché + refresco)       errores de dominio → 4xx        Orchestrator (4 agentes), ApprovalService,
                                                                         own_calendar, ReportsService, ImpactService
```
Errores de dominio → HTTP: `NotFoundError` 404 · `ConcurrencyError` / transición inválida / propuesta ya decidida 409 ·
actor no humano 403 · validación 422. En producción local, `uvicorn` sirve también `frontend/dist`.
