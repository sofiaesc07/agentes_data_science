# Guía de las 10 ejecuciones de evaluación

Esta sesión produce la evidencia de "Impacto medido" del documento final: la misma métrica de la línea base, medida
con el sistema en al menos 10 ejecuciones. Toma entre una y dos horas.

## Antes de empezar

- La app corre con el LLM activo: `podman compose up --build`, y http://localhost:8000/api/config dice
  `LLM activo (openrouter:anthropic/claude-haiku-5.5)`.
- Cada persona entra con su propio nombre en el perfil: queda como autor en la bitácora.
- Roles:
  - **Analista**: Sofía, dueña de la tarea. Opera la app como lo haría en su trabajo.
  - **Solicitante**: Audrick. Responde las preguntas como lo haría la gerencia que firma cada solicitud, con respuestas
    coherentes con el caso y fuentes que existirían en una empresa ("tabla de transacciones del POS", no "fuente X").
- Se usan las solicitudes ficticias `data_samples/solicitudes/SOL-01.txt` a `SOL-10.txt`.
- Las solicitudes de ejemplo de `scripts/cargar_ejemplos.py` están marcadas como demo y no cuentan en el impacto.

## Por cada solicitud

1. **Recepción.** El solicitante "envía" la solicitud y el analista arranca el cronómetro. En **Proyectos → Nuevo
   proyecto**: pegar el texto, poner `SOL-0N` como identificador, elegir el canal, dejar la fecha y hora de ahora y
   activar **Proyecto de evaluación**.
2. **Procesar con agentes.** Anotar la cobertura de la ficha v1 y cuántas preguntas hizo el Agente 2, separando las
   de confirmación ("Sobre «…», entendimos: «…». ¿Es correcto?") de las abiertas.
3. **Aprobar todo** en la propuesta del Agente 4: crea las tareas de seguimiento con su recordatorio en el calendario.
4. **Aclaraciones → Registrar ronda de aclaración** con las preguntas que se envían al solicitante.
5. El solicitante responde de palabra y el analista registra cada respuesta en **Responder → Registrar respuesta del
   solicitante**. En las preguntas de confirmación se anota si la propuesta del LLM era correcta o hubo que corregirla.
6. **Reprocesar con agentes.** Si quedan preguntas, se repite desde el paso 4: cada repetición es una ronda más.
7. Revisar la **Ficha técnica**, corregir lo que haga falta y **Aprobar ficha**. Se detiene el cronómetro.

## Hoja de la sesión

| Caso | Minutos activos | Cobertura v1 | Preguntas abiertas | Confirmaciones | Propuestas correctas | Rondas | Notas |
|---|---|---|---|---|---|---|---|
| SOL-01 | | | | | | | |
| SOL-02 | | | | | | | |
| SOL-03 | | | | | | | |
| SOL-04 | | | | | | | |
| SOL-05 | | | | | | | |
| SOL-06 | | | | | | | |
| SOL-07 | | | | | | | |
| SOL-08 | | | | | | | |
| SOL-09 | | | | | | | |
| SOL-10 | | | | | | | |

"Minutos activos" es el tiempo de trabajo del analista. La app calcula aparte el tiempo de ciclo, de la recepción a la
aprobación, y lo muestra en **Reportes**.

## Al terminar

- **Reportes → Impacto contra las metas de la propuesta**: cobertura v1, rondas, recordatorios y conflictos, calculados
  de la base de datos.
- **Bitácora → Exportar CSV**: el extracto real de la bitácora para el documento.
- Capturas: la ficha de un caso completo, una pregunta de confirmación, el calendario con recordatorios, una solicitud
  fuera de alcance rechazada (Agentes) y la bitácora.

## Cómo comparar con la línea base

La línea base de la propuesta (20 h por solicitud, 7 rondas, 10 % de cobertura v1 y 2 de 10 pendientes sin
seguimiento) viene del trabajo real de Sofía, con solicitudes que no se pueden publicar. Esas solicitudes no son
`SOL-01` a `SOL-10`, así que la comparación es entre promedios, y el documento debe decirlo.

- **Tiempo:** las 20 h incluyen la espera del solicitante real, que en esta sesión responde al instante. Se comparan
  por separado el tiempo activo del analista y el tiempo de ciclo, sin presentarlos como la misma cifra.
- **Comparación del mismo caso (opcional, recomendada):** Sofía hace a mano, con cronómetro, dos o tres de las
  solicitudes de ejemplo antes de usar la app, y las registra en **Reportes → Registrar línea base (proceso manual)**
  con su evidencia. Así **Reportes** puede comparar el mismo caso con y sin el sistema.
- Nada se completa con cifras estimadas: lo que no se midió queda como pendiente en el documento.
