# Pitch — 10 minutos

| Bloque | Tiempo | Contenido |
|---|---|---|
| 1. Problema | 1:30 | Las solicitudes llegan incompletas. Hoy: 20 h por solicitud, 7 rondas de aclaración, a lo sumo 10 % de los campos en la primera ficha y 2 de 10 pendientes sin seguimiento a tiempo |
| 2. Solución | 2:00 | Diagrama del documento final: 4 agentes, gobernanza en código, reglas que mandan y LLM que completa y se verifica, 3 puntos de intervención humana, calendario sin traslapes y bitácora |
| 3. Demo | 4:00 | `docs/DEMO_SCRIPT.md`: caso normal, información faltante, seguimiento y un rechazo |
| 4. Impacto y adopción | 2:00 | Las 4 metas de la propuesta contra lo medido en la sesión de evaluación (`docs/EVALUACION.md`). Costo: unos US$0.00026 por solicitud. Para producción: autenticación, LLM aprobado o anonimización, canal real de solicitudes y Postgres |
| Cierre | 0:30 | Recomendación |

## Preguntas probables del panel

- **¿Cómo se entera el Agente 4 del estado?** Lee la base, donde solo una persona cambia el estado: al registrar la
  ronda, la respuesta o la aprobación de la ficha. Cada cambio queda en el historial con autor y motivo. El calendario
  no es fuente de estado (`request_service.py`, `task_service.py`).
- **¿Cómo evitan conflictos de horario?** Bloques hábiles de 15 min, búsqueda del primer bloque libre y nueva
  comprobación al aprobar (`own_calendar.py`, `test_own_calendar.py`).
- **¿Qué pasa si la solicitud dice «base de datos 1»?** No cuenta como fuente y se pregunta por el sistema y la tabla
  exactos. Tampoco puede entrar por otro campo: si el LLM la propone como variable, las reglas la descartan.
- **¿Y si el LLM inventa?** Solo busca lo que las reglas no encontraron y cada valor debe traer una cita literal. La
  frecuencia, el periodo, las opciones y las fuentes se verifican con reglas; lo demás queda por confirmar y no cuenta
  en la cobertura (`check_llm_value`, `tests/test_verificacion_llm.py`).
- **¿Por qué Claude Haiku 5.5?** Responde en 1 a 3 s y cuesta unos US$0.00026 por solicitud. Cambiar de modelo es
  cambiar `LLM_MODEL`.
- **¿Qué es real y qué es ficticio?** Las solicitudes son ficticias y realistas, con el aval del catedrático asistente.
  La línea base es del trabajo real de Sofía; la medición con el sistema es la sesión de evaluación.
- **¿Qué hizo la IA y qué hicieron ustedes?** Sección 8 del documento final.
