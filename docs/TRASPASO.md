# Traspaso: dónde va el proyecto y qué falta

Estado al 4/12/2026. Lo lee cualquiera que retome el trabajo, persona o agente: `CLAUDE.md` lo importa, así que Claude
Code lo carga solo al abrir el repositorio. Quien cierre una sesión de trabajo actualiza este archivo en su PR.

## Para retomar con Claude Code

1. `git switch develop && git pull`, y una vez: `git config core.hooksPath .githooks`.
2. Copiar `.env.example` como `.env` y poner una clave propia de OpenRouter (`LLM_PROVIDER=openrouter`,
   `LLM_MODEL=anthropic/claude-haiku-5.5`). La clave no se comparte ni se sube.
3. Abrir Claude Code en la carpeta del repositorio y empezar con:

   > Lee CLAUDE.md y docs/TRASPASO.md. Soy Sofía; dime qué me toca y empecemos por lo más urgente para la entrega
   > del 6/12.

## Fechas

| Qué | Cuándo |
|---|---|
| Documento final de *Data Science at Work* | 6/12/2026, 11:59 p.m. |
| Pitch de *Data Science at Work* | del 7 al 11/12/2026 |
| Hackathon de *Product Development* | sesiones 9 y 10 (fecha por confirmar) |

## Lo que ya está

- La app completa: cuatro agentes con aprobación humana, bitácora, reportes de impacto, Google Calendar (probado con un
  simulador) y la interfaz web. Corre con `docker compose up --build` o `podman compose up --build` en
  http://localhost:8000.
- El LLM (Haiku 5.5 por OpenRouter) solo completa lo que las reglas no encontraron. Lo que no se puede verificar queda
  "por confirmar" y el Agente 2 lo pregunta como confirmación.
- El Agente 4 lee la respuesta del solicitante y propone qué pregunta contesta cada parte, con su cita. Una persona
  aprueba cada propuesta.
- Grabaciones sin transcribir: **Nuevo proyecto → subir una grabación** la convierte en texto con Whisper.
- Comparación de modelos con MLflow (`docs/COMPARACION_MODELOS.md`), ahora con precisión y exhaustividad medidas contra
  `data_samples/etiquetas_referencia.yaml`.
- Despliegue opcional en OpenShift con Helm (`deploy/openshift/`). Corre en el sandbox de Audrick.
- Dependabot revisa cada semana las dependencias de Python, del frontend y las acciones de GitHub, y abre PR hacia
  `develop`.
- El documento final en LaTeX está en `docs/documento_final/`. Lo que falta está en rojo con `\pendiente{...}`.

## Pendientes

### Sofía

1. **Revisar las etiquetas de referencia** (`data_samples/etiquetas_referencia.yaml`). Son un borrador de Claude. Para
   cada solicitud, revisar que lo esperado en cada campo sea lo que la solicitud dice. Después cambiar `estado` a
   `revisado`, poner su nombre en `revisado_por` y volver a correr
   `python scripts/comparar_modelos.py reglas anthropic/claude-haiku-5.5`. Si cambian las cifras, actualizar
   `docs/COMPARACION_MODELOS.md` y el documento.
2. **Proteger `main` y `develop`** en GitHub (requiere permisos de administración, que Audrick no tiene). En *Settings →
   Branches*: PR obligatorio, checks `calidad`, `pytest`, `frontend`, `imagen` y `flujo` en verde, sin force-push ni
   borrado.
3. **Activar las alertas de Dependabot** en *Settings → Code security*: *Dependabot alerts* y *Dependabot security
   updates*. El archivo `.github/dependabot.yml` ya está, pero las alertas solo las activa quien administra el repo.
4. **Sus partes del documento**: qué construyó y revisó, cómo usó la IA y quién le daría mantenimiento.

### Los dos

1. **La sesión de evaluación** (`docs/EVALUACION.md`), de una a dos horas. Sofía opera como analista y Audrick responde
   como solicitante. Con esa sesión se llenan la tabla de impacto, el resumen ejecutivo y la recomendación.
2. **Opcional, recomendado:** que Sofía haga a mano, con cronómetro, dos o tres solicitudes antes de usar la app, y las
   registre en **Reportes → Registrar línea base**.
3. **Google Calendar:** probarlo con una cuenta real (`docs/GOOGLE_CALENDAR.md`) o dejar escrito en el documento que
   solo se probó con un simulador.
4. **Documento:** contribuciones, qué harían distinto, el extracto de la bitácora y las capturas. Antes de entregar
   no debe quedar ningún `\pendiente`.
5. **Pitch y video** (`docs/PITCH_OUTLINE.md`, `docs/DEMO_SCRIPT.md`). El video es opcional: poner el enlace o quitar
   la sección C del documento.
6. **Al entregar:** integrar `develop` a `main` y poner la etiqueta `entrega-dsaw` en ese commit. Después,
   `entrega-hackathon`.

### Para después de la entrega

- **Solicitudes nuevas para medir exactitud fuera de muestra.** Las reglas se ajustaron con `SOL-01` a `SOL-10`, así
  que su precisión ahí (95 %) es optimista. Cinco solicitudes nuevas, escritas por Sofía con sus etiquetas, darían una
  cifra honesta.
- **Solicitudes parecidas:** mostrar las fichas aprobadas que se parecen a una solicitud nueva.

## Pendientes del documento

Cada uno está en rojo en el PDF. Para listarlos: buscar `\pendiente{` en `docs/documento_final/documento_final.tex`.

| Sección | Qué falta | Quién | Depende de |
|---|---|---|---|
| Portada | Carnés en `datos_portada.tex` | Cada quien en su copia | — |
| Resumen ejecutivo | Impacto medido y recomendación | Los dos | Sesión de evaluación |
| Arquitectura | Google Calendar: prueba real o aclarar que se usó un simulador | Los dos | Decisión |
| Arquitectura | Decidir el modelo con las etiquetas revisadas | Sofía revisa y los dos deciden | Revisión de etiquetas |
| Evidencia de los requerimientos | Extracto de la bitácora y capturas | Los dos | Sesión de evaluación |
| Evidencia de los requerimientos | Qué construyó y revisó cada integrante | Cada quien lo suyo | — |
| Impacto medido | Tabla con lo medido, comparación del mismo caso y lectura contra la meta | Los dos | Sesión de evaluación |
| Plan de adopción | Quién le daría mantenimiento y cuántas horas al mes | Sofía | — |
| Lecciones aprendidas | Qué haríamos distinto y contribuciones | Los dos | — |
| Uso de IA | Lo que usó cada integrante | Cada quien lo suyo | — |
| Anexos | Hoja de la sesión llena y enlace del video, o quitar la sección C | Los dos | Sesión de evaluación |

## Cómo compilar el documento

En `docs/documento_final/`:

1. Copiar `datos_portada.example.tex` como `datos_portada.tex` y escribir los carnés. Ese archivo no se sube porque el
   repositorio es público.
2. Compilar con `latexmk -pdf documento_final.tex`, o subir la carpeta a Overleaf.

El PDF y los archivos de compilación no se suben.

## Decisiones tomadas

Están en `DECISIONES.md`: D-001 el flujo de Git, D-002 Containerfile y compose, D-003 el modelo del LLM y D-004 cómo
se mide la exactitud.
