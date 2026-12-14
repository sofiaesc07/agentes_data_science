# Traspaso: dónde va el proyecto y qué falta

Estado al 13/12/2026. Lo lee cualquiera que retome el trabajo, persona o agente: `CLAUDE.md` lo importa, así que Claude
Code lo carga solo al abrir el repositorio. Quien cierre una sesión de trabajo actualiza este archivo en su PR.

## Para retomar con Claude Code

1. `git switch develop && git pull`, y una vez: `git config core.hooksPath .githooks`.
2. Actualizar el entorno: `pip install -r requirements.txt -r requirements-dev.txt`.
3. Copiar `.env.example` como `.env` y poner una clave propia de OpenRouter (`LLM_PROVIDER=openrouter`,
   `LLM_MODEL=anthropic/claude-haiku-5.5`). La clave no se comparte ni se sube.
4. Abrir Claude Code en la carpeta del repositorio y empezar con:

   > Lee CLAUDE.md y docs/TRASPASO.md. Dime qué me toca y empecemos por lo más urgente.

## Fechas

| Qué | Cuándo |
|---|---|
| Documento final de *Data Science at Work* | 6/12/2026. Completo en `main` desde ese día (PR #23) |
| Pitch de *Data Science at Work* | del 7 al 11/12/2026 |
| Hackathon de *Product Development* | sesiones 9 y 10 (fecha por confirmar) |

## Lo que ya está

- La app completa: cuatro agentes con aprobación humana, bitácora, reportes de impacto, Google Calendar y la interfaz
  web. Corre con `docker compose up --build` o `podman compose up --build` en http://localhost:8000.
- Google Calendar se probó con una cuenta real el 6/12 desde el despliegue de OpenShift de Sofía, y con un simulador en
  `tests/test_google_calendar_mock.py`.
- El LLM (Haiku 5.5 por OpenRouter) solo completa lo que las reglas no encontraron. Lo que no se puede verificar queda
  "por confirmar" y el Agente 2 lo pregunta como confirmación.
- El Agente 4 lee la respuesta del solicitante y propone qué pregunta contesta cada parte, con su cita. Una persona
  aprueba cada propuesta.
- Grabaciones sin transcribir: **Nuevo proyecto → subir una grabación** la convierte en texto con Whisper.
- Comparación de modelos con MLflow (`docs/COMPARACION_MODELOS.md`), con precisión y exhaustividad medidas contra
  `data_samples/etiquetas_referencia.yaml`.
- Sesión de evaluación del 6/12: las 10 solicitudes ficticias, solo con reglas y respuestas escritas de antemano.
  Cobertura v1 de 73.3 %, 0.7 rondas en promedio y 42 pendientes con recordatorio. El detalle está en el documento.
- Despliegue opcional en OpenShift con Helm (`deploy/openshift/`). La demo del documento corre en el sandbox de Sofía,
  que vence a los 30 días.
- Dependabot abre cada semana PR hacia `develop` con las dependencias de Python, del frontend y las acciones.
- El documento final en LaTeX está en `docs/documento_final/`, sin pendientes.

## Pendientes

### Sofía

1. **Subir lo que cita el documento y no está en el repositorio:** `scripts/evaluar_demo.py`,
   `evidence/evaluacion_demo.csv` y `evidence/bitacora_evaluacion_demo.csv`. El documento dice que la sesión se repite
   con ese script; sin él, nadie más puede reproducir las cifras.
2. **Revisar las etiquetas de referencia** (`data_samples/etiquetas_referencia.yaml`), que siguen en borrador. Después
   cambiar `estado` a `revisado`, poner su nombre en `revisado_por`, volver a correr
   `python scripts/comparar_modelos.py reglas anthropic/claude-haiku-5.5 deepseek/deepseek-v4-flash` y decidir el modelo
   (D-003, D-004).
3. **Proteger `main` y `develop`** (requiere administración; hoy ninguna está protegida). En *Settings → Branches*: PR
   obligatorio, checks `calidad`, `pytest`, `frontend`, `imagen` y `flujo` en verde, sin force-push ni borrado.
4. **Activar las alertas de Dependabot** en *Settings → Code security*: *Dependabot alerts* y *Dependabot security
   updates*.

### Los dos

1. **Etiqueta `entrega-dsaw`** en `9ae632c`, el commit de `main` con el documento completo.
2. **Hackathon:** confirmar la fecha de las sesiones 9 y 10, preparar la demo (`docs/DEMO_SCRIPT.md`) y poner
   `entrega-hackathon` al terminar.
3. **Integrar por `develop`.** El PR #23 entró directo a `main`; se sincronizó `develop` después. Los cambios van a una
   rama corta, de ahí a `develop` y de `develop` a `main`.

### Para después de las entregas

- **Solicitudes nuevas para medir exactitud fuera de muestra.** Las reglas se ajustaron con `SOL-01` a `SOL-10`, así
  que su precisión ahí (95 %) es optimista.
- **Cronometrar al analista** en un piloto con solicitudes reales: el tiempo no se midió en la evaluación.
- **No pedirle al LLM los campos opcionales**, donde está la mayoría de sus errores (`docs/COMPARACION_MODELOS.md`).
- **Solicitudes parecidas:** mostrar las fichas aprobadas que se parecen a una solicitud nueva.

## Cómo compilar el documento

En `docs/documento_final/`:

1. Copiar `datos_portada.example.tex` como `datos_portada.tex` y escribir los carnés. Ese archivo no se sube porque el
   repositorio es público.
2. Compilar con `latexmk -pdf documento_final.tex`, o subir la carpeta a Overleaf.

El PDF y los archivos de compilación no se suben.

## Decisiones tomadas

Están en `DECISIONES.md`: D-001 el flujo de Git, D-002 Containerfile y compose, D-003 el modelo del LLM y D-004 cómo
se mide la exactitud.
