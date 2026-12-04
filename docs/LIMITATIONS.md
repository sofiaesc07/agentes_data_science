# Limitaciones reales

## Medición
1. **No hay mediciones registradas.** La pantalla Impacto muestra PENDIENTE. El equipo debe procesar las 10 solicitudes
   de evaluación (marcadas como tales) y registrar la línea base manual con evidencia (tiempo, rondas, cobertura y
   pendientes sin seguimiento).
2. La propuesta mide la línea base con «las últimas 10 solicitudes reales». Por confidencialidad, y según el
   catedrático asistente, se usan solicitudes ficticias realistas. Lo que debe ser real es la **medición**: alguien del
   equipo hace el proceso manual y luego con el sistema, y cronometra ambos. Hay que declararlo en el informe.
3. El tiempo del sistema va de la recepción a la aprobación e incluye la espera de respuestas del solicitante. Con datos
   ficticios, las respuestas las da un integrante en el papel de solicitante. Documenten cómo lo hicieron.

## Agentes
4. **Sin LLM por defecto.** La interpretación usa reglas y patrones (encabezados, marcadores, catálogo de fuentes). Rinde
   bien en correos y documentos con estructura razonable; en transcripciones desordenadas (p. ej. SOL-02) detecta menos
   campos y por eso pregunta más. Con LLM, este solo busca los campos que las reglas no encontraron, y solo se acepta lo que trae evidencia literal. Además, la frecuencia, el periodo, la prioridad y las variables se verifican con reglas (`check_llm_value`), y lo descartado queda en la bitácora (`descartados_llm`). Los campos de texto libre, como criterios de aceptación o restricciones, no se pueden verificar así: con `anthropic/claude-haiku-5.5` el LLM llega a poner ahí entregables, periodos o fechas. Por eso lo que no se verifica queda como propuesta «por confirmar»: no cuenta en la cobertura, en los obligatorios se le pregunta al solicitante si es correcto y en los opcionales lo revisa quien aprueba la ficha. Con las 10 solicitudes de ejemplo, la cobertura queda igual que con solo reglas (73.3 %) y 11 de las 32 preguntas pasan de abiertas a confirmaciones.
5. La llamada real al LLM se probó con OpenRouter y `anthropic/claude-haiku-5.5` sobre las 10 solicitudes de ejemplo. Las pruebas automáticas usan un transporte simulado.
6. La detección de inyección y de intenciones fuera de rol funciona por patrones y no es exhaustiva. La garantía de
   fondo es estructural: los agentes no escriben y `TaskService` rechaza actores-agente.
7. Una sola plantilla y un tipo de solicitud (alcance de la propuesta).

## Calendario
8. Es un calendario propio: no lee la agenda real de nadie. «Sin conflictos» significa sin traslapes entre los
   recordatorios del sistema. No contempla feriados.
9. Un recordatorio por pendiente (meta: 100 % con recordatorio). Si una solicitud trae muchas preguntas, se generan
   varios bloques consecutivos de 15 min.
10. Google Calendar: probado con un simulador de la API y con una credencial de cuenta de servicio de prueba hasta la red (el entorno de desarrollo no tenía salida a Google). Falta verificarlo con la cuenta real del equipo.
11. El sistema **no envía** correos ni notificaciones: genera el texto de la ronda y la persona lo envía.

## Operación
12. **Sin autenticación**: el perfil de la web (cabecera `X-User`) o «Usuario actual» en Streamlit sirven de trazabilidad para una demo o un equipo pequeño. En producción haría
    falta SSO.
13. No hay seguimiento en segundo plano con la app cerrada, salvo programando `scripts/run_tracking.py`.
14. SQLite es para un solo equipo y una sola máquina.
15. El diagrama Mermaid no se pudo renderizar en el entorno de desarrollo; hay que validarlo en mermaid.live.
16. Las capturas de `evidence/screenshots` son de la app real corriendo, con solicitudes demo ficticias.
17. La API acepta CORS solo desde `localhost:5173` (desarrollo). Para publicarla en internet harían falta
    autenticación, HTTPS y una base persistente (p. ej., Postgres): no está preparada para eso.
18. Los componentes de UI siguen el estilo shadcn/ui, pero se escribieron a mano sobre Radix: el CLI de shadcn no tenía
    acceso a su registro en el entorno de desarrollo. `components.json` queda listo para usar el CLI más adelante.
19. La imagen Docker no se pudo construir en el entorno de desarrollo (sin acceso a Docker Hub). Se reprodujeron sus
    pasos fuera de Docker (npm ci + build, pip install en Python 3.12, misma estructura de archivos, healthcheck) y la
    app arrancó y respondió. GitHub Actions construye la imagen en cada push.
20. El soporte de Postgres está probado a nivel de configuración (normalización de la URL); no se conectó a un
    servidor Postgres real.
