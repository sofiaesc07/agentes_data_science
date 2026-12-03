# Pitch — 10 minutos

| Bloque | Tiempo | Contenido |
|---|---|---|
| 1. Problema | 1:30 | Las solicitudes llegan incompletas: varias rondas de aclaración, fuentes y criterios sin definir, contradicciones tardías, pendientes olvidados. Línea base ⛔ (h por solicitud, rondas, % campos, pendientes sin seguimiento) |
| 2. Solución | 2:00 | Diagrama (`docs/architecture.mmd`): 4 agentes, JSON con esquema, plantilla .yaml, calendario propio, revisión humana, bitácora. Una línea por requerimiento |
| 3. Demo | 4:00 | `docs/DEMO_SCRIPT.md` (caso normal, faltantes y fuentes genéricas, seguimiento, rechazo) |
| 4. Impacto y adopción | 2:00 | Las 4 metas de la propuesta contra los resultados medidos ⛔. Para producción: autenticación, LLM con anonimización, conector al gestor de tickets real |
| Cierre | 0:30 | Recomendación |

## Preguntas probables del panel

- **¿Cómo se entera el Agente 4 del estado?** Por lo que registra una persona en la app: ronda enviada, respuesta y
  aprobación. El calendario no es fuente de estado (`request_service.py`).
- **¿Cómo evitan conflictos de horario?** Bloques hábiles de 15 min, búsqueda del primer bloque libre y nueva
  comprobación al aprobar (`own_calendar.py`, `test_own_calendar.py`).
- **¿Qué pasa si la solicitud dice «base de datos 1»?** El Agente 2 la marca como genérica, no cuenta para la cobertura
  y pregunta por el sistema y la tabla exactos. Si la respuesta sigue siendo genérica, el campo sigue por aclarar.
- **¿Y si el LLM inventa?** Solo se acepta un elemento cuya evidencia aparezca literalmente en la solicitud.
- **¿Qué es real y qué es ficticio?** Las solicitudes son ficticias y realistas (permitido por el curso). Las mediciones
  de tiempo y rondas son reales ⛔.
- **¿Qué hizo la IA y qué hicieron ustedes?** ⛔ Sección 8 del informe.
