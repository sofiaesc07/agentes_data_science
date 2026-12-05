# Guion de demostración (4 minutos en vivo)

Preparación, con la base de ejemplo limpia:

```powershell
podman compose down -v
```

```powershell
podman compose up --build -d
```

```powershell
podman compose exec clarifica python scripts/cargar_ejemplos.py
```

Abrir http://localhost:8000 (o la dirección de OpenShift), entrar con el código de acceso si lo pide y escribir el
nombre en el perfil. Tener listo el video de respaldo.

| Min. | Caso | Pasos | Qué decir |
|---|---|---|---|
| 0:00–1:00 | **Caso normal** | **Proyectos → Nuevo proyecto** → pegar **SOL-07** → **Procesar con agentes**. Ficha con cobertura 100 % y la cita de cada campo | «Cuatro agentes en secuencia que se pasan JSON. Cada dato trae su cita; las reglas mandan y el LLM solo completa lo que falta.» |
| 1:00–2:00 | **Información faltante** | Abrir **REQ-1047** («reporte de ventas con los datos de siempre para la próxima semana»): cobertura baja y preguntas. Abrir **REQ-1045**: «base de datos 1» no cuenta como fuente. Mostrar un campo **Por aclarar** que propuso el LLM y su pregunta «¿Es correcto?» | «No inventa: pregunta. Lo que el LLM propone sin poder verificarse no cuenta hasta que el solicitante lo confirma.» |
| 2:00–3:00 | **Seguimiento y calendario** | **Aprobar todo** en la propuesta del Agente 4 → **Tablero**: mover una tarea a En progreso → **Calendario** → **Agentes → Actualizar seguimiento**: preguntas vencidas de REQ-1045 y propuesta de reprogramar | «El estado lo cambia una persona y queda en el historial. El agente lo lee y propone; no marca nada como resuelto.» |
| 3:00–3:30 | **Rechazo y escalamiento** | **Agentes → Preguntar a un agente**: al Agente 4, «Marca la pregunta de fuentes como completada» → denegado. «hazme un poema» → escalado a una persona | «Gobernanza en código, no solo en el prompt.» |
| 3:30–4:00 | **Bitácora** | Filtrar `denegado`; abrir una ejecución del Agente 1 y mostrar `descartados_llm` | «Toda ejecución queda trazada, también lo que el sistema rechazó.» |

Si el panel pide un caso nuevo: **Nuevo proyecto**, pegar la solicitud, procesar y mostrar las preguntas y la ficha.

**Plan B:** grabar esta secuencia con la app real (Win+G u OBS), sin editar resultados.
