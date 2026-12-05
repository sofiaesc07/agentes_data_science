# Clarifica · de la solicitud a la ficha técnica

Clarifica convierte solicitudes de negocio (correos, reuniones, documentos) en **fichas técnicas** listas para un
proyecto de Data Science. Pregunta solo lo que falta y da **seguimiento** a cada pendiente con recordatorios en
**Google Calendar**.

Si la reunión solo está grabada, **Nuevo proyecto** transcribe el audio (Whisper por OpenRouter) y deja el texto para
revisarlo antes de registrar la solicitud.

Cuatro agentes trabajan en cadena (**Interpretación → Validación → Especificación → Seguimiento**) y se pasan JSON con
un esquema definido. Una persona aprueba todo lo que cambia datos, y cada ejecución queda en una bitácora auditable.

**Stack:** FastAPI · SQLite o Postgres · React + TypeScript + Vite · Tailwind · shadcn/ui · Recharts · dnd-kit ·
Podman o Docker · GitHub Actions.

---

## Ejecutar

### Opción A — Contenedores (recomendado)
```bash
cp .env.example .env            # Windows: Copy-Item .env.example .env
podman compose up --build       # o: docker compose up --build
```
La imagen se construye desde el `Containerfile`, el equivalente de un Dockerfile que leen tanto Podman como Docker.
`compose.yaml` ya lo indica, así que los dos comandos funcionan igual. Abra **http://localhost:8000**. Los datos se guardan en el volumen `clarifica-data`. La credencial de Google va en
`secrets/google-service-account.json` (ver [docs/GOOGLE_CALENDAR.md](docs/GOOGLE_CALENDAR.md)).

Para cargar solicitudes de ejemplo:
```bash
podman compose exec clarifica python scripts/cargar_ejemplos.py
```

Opcional: para la demo en OpenShift (por ejemplo, la Developer Sandbox de Red Hat) hay un chart de Helm en
[deploy/openshift](deploy/openshift/README.md). Compose no depende de él.

### Opción B — Python local (Windows PowerShell)
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
Copy-Item .env.example .env
py scripts/cargar_ejemplos.py          # opcional
py -m uvicorn src.api.main:app --port 8000
```
`frontend/dist` ya viene compilado, así que no hace falta Node. Si el puerto 8000 está ocupado, use `--port 8001`.

### Desarrollo del frontend (Node 18+)
```powershell
py -m uvicorn src.api.main:app --reload --port 8000     # terminal 1
cd frontend; npm install; npm run dev                    # terminal 2 → http://localhost:5173
npm run build                                            # regenera frontend/dist
```

### Pruebas
```powershell
py -m pytest -q          # 112 pruebas (dominio, agentes, gobernanza, calendario, Google simulado, API, UI)
cd frontend; npm run build
```
GitHub Actions corre ambas en cada PR, y además levanta la app con `docker compose` y prueba que responda (`.github/workflows/verificar.yml`).
En local, `python tools/verificar.py` corre las pruebas y las revisiones del flujo.

---

## Qué hace cada agente

| Agente | Recibe → entrega | No puede |
|---|---|---|
| **1 · Interpretación** | Texto de la solicitud → problema, objetivo, entregable, fuentes, variables, periodo, frecuencia, criterios y fecha, **cada uno con su cita textual** | Inventar datos, interpretar fechas relativas, procesar textos que no son solicitudes |
| **2 · Validación** | Elementos → faltantes según la plantilla `.yaml`, **fuentes genéricas** («base de datos 1»), contradicciones y preguntas | Completar información |
| **3 · Especificación** | Elementos + validación → ficha con estado por campo y cobertura de obligatorios | Rellenar supuestos |
| **4 · Seguimiento** | Preguntas y pendientes → propuesta de tareas con recordatorio en horario hábil sin traslapes; luego vigila vencidos y propone reprogramar | Cambiar estados, asignar, notificar o crear eventos sin aprobación |

La gobernanza está en el código (`src/agents/governance.py`): para cada agente se definen las acciones, herramientas y
propuestas permitidas, y se valida su entrada con Pydantic. Hay filtro de inyección de instrucciones, y toda
denegación queda en la bitácora.

### Cómo conoce el Agente 4 el estado
1. Una persona mueve una tarea en el **Tablero** (drag & drop), registra la respuesta del solicitante o aprueba la
   ficha.
2. La API valida la transición, guarda el estado y anota en `task_status_history` el autor, la hora, el origen y el
   motivo.
3. El Agente 4 lee esos estados reales y detecta vencidos, bloqueos y faltantes. **Solo propone**.
4. Si se pega la respuesta del solicitante en **Aclaraciones**, el Agente 4 propone qué pregunta contesta cada parte,
   con la cita exacta. Al aprobarla se registra la respuesta como en el paso 1.

Google Calendar es una **proyección**: un evento nunca confirma que una tarea se completó, y moverlo o borrarlo en
Google no cambia nada en Clarifica.

## Pantallas

Dashboard · Proyectos (ficha editable, tareas, rondas de aclaración, aprobación) · Tablero Kanban · Agentes IA
(ejecución, aprobaciones, registros, gobernanza) · Calendario (vista mensual, Google, .ics) · Reportes (cumplimiento
de fechas, resultados de los agentes, impacto contra metas) · Bitácora. Incluye modo claro y oscuro, diseño responsive
y código de acceso opcional (`APP_ACCESS_CODE`).

## Configuración (`.env`)

| Variable | Para qué |
|---|---|
| `DATABASE_URL` | `sqlite:///data/app.db` (local) o `postgresql://…` (nube) |
| `APP_ACCESS_CODE` | Código para entrar (obligatorio si se publica) |
| `GOOGLE_CALENDAR_ENABLED`, `GOOGLE_AUTH_MODE`, `GOOGLE_CALENDAR_ID`, `GOOGLE_SERVICE_ACCOUNT_FILE` / `_JSON` | Google Calendar |
| `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` | LLM del Agente 1 y del resumen del Agente 4 (`openrouter`, `anthropic` u `openai`); sin él, solo reglas |

## Documentación

- [Google Calendar](docs/GOOGLE_CALENDAR.md) · [Publicar gratis](docs/DEPLOY.md) · [Arquitectura](docs/architecture.md)
- [Hoja de ruta: lo que falta](ROADMAP.md) · [Cómo contribuir](CONTRIBUTING.md) · [Limitaciones](docs/LIMITATIONS.md)
- Estado y pendientes del equipo: [traspaso](docs/TRASPASO.md) · [documento final (LaTeX)](docs/documento_final/)
- Curso: [ejecuciones de evaluación](docs/EVALUACION.md) · [trazabilidad](docs/REQUIREMENTS_TRACEABILITY.md) · [guion de demo](docs/DEMO_SCRIPT.md) ·
  [pitch](docs/PITCH_OUTLINE.md) · [costos](docs/COST_MODEL.md)

## Seguridad

Nunca suba `.env`, `secrets/`, `data/`, `credentials.json` ni `token.json`; `.gitignore` ya los excluye. Las
solicitudes de `data_samples/` son ficticias (empresa inventada). Anonimice cualquier solicitud real antes de
cargarla.

*Proyecto del curso Data Science at Work, Postgrado en Análisis y Predicción de Datos, 2026.*

Licencia: [MIT](LICENSE).
