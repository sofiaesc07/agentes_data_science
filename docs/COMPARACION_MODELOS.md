# Comparación de modelos

`scripts/comparar_modelos.py` corre el flujo completo sobre las 10 solicitudes de ejemplo, un modelo a la vez, en
bases desechables. `reglas` es la línea base sin LLM. Los resultados están en `evidence/comparacion_modelos.csv`, la
exactitud por campo en `evidence/exactitud_por_campo.csv` y todo queda en MLflow (experimento
`clarifica-comparacion-modelos`).

```powershell
podman compose --profile mlflow up -d mlflow
```

```powershell
$env:MLFLOW_TRACKING_URI = "http://localhost:5000"; python scripts/comparar_modelos.py reglas anthropic/claude-haiku-5.5 google/gemini-3.1-flash-lite deepseek/deepseek-v4-flash
```

## Exactitud contra las etiquetas de referencia

Corrida del 4/12/2026, con las etiquetas de `data_samples/etiquetas_referencia.yaml` **en borrador**: las cifras son
preliminares hasta que el equipo las revise (D-004).

| Modelo | Precisión | Exhaustividad | Por confirmar | Descartadas por las reglas | Confirmaciones | s por solicitud | US$ por las 10 |
|---|---|---|---|---|---|---|---|
| Solo reglas | 94.9 % | 95.4 % | — | — | 0 | 0.11 | 0 |
| `anthropic/claude-haiku-5.5` (actual) | 80.7 % | 97.7 % | 28 | 17 | 10 | 1.88 | 0.0024 |
| `google/gemini-3.1-flash-lite` | 83.3 % | 98.5 % | 24 | 12 | 7 | 1.43 | 0.0038 |
| `deepseek/deepseek-v4-flash` | 84.9 % | 99.2 % | 21 | 12 | 11 | 2.08 | 0.0007 |

- **Precisión:** de todo lo que el Agente 1 propone, incluido lo que queda por confirmar, qué parte coincide con lo que
  dice la solicitud. **Exhaustividad:** de lo que dice la solicitud, qué parte recoge alguna propuesta.
- **El LLM recoge casi todo lo que faltaba, a costa de proponer de más.** Casi todos sus errores están en campos
  opcionales que la solicitud no menciona: con Haiku, 10 de 12 restricciones y 7 de 9 usuarios finales propuestos no
  están en el texto. Esas propuestas quedan por confirmar y no cuentan en la cobertura, pero aparecen en la ficha.
- **Las reglas fallan en lo mismo con o sin LLM:** objetivo (75 %) y resultado esperado (71 %), porque los marcadores
  ("necesitamos", "reporte", "modelo") atrapan oraciones que hablan de la fecha, las fuentes o un criterio, y variables
  (86 % de exhaustividad), porque no ven las que no vienen en una lista.
- **Cobertura v1:** 73.3 % con todos, igual que con solo reglas, porque lo no verificado no cuenta hasta que una
  persona lo confirma. Preguntas: 32 con todos.
- **Una sola corrida por modelo.** Los LLM varían entre corridas: la primera comparación del mismo día dio a Haiku 33
  propuestas por confirmar y 16 descartadas.
- **Sonnet 5.5 no funciona con el agente:** OpenRouter responde «Reasoning is mandatory for this endpoint and cannot be
  disabled», y el agente desactiva el razonamiento porque con él Haiku gastaba todos los tokens y no respondía.

## Lo que esta comparación no mide

- **Exactitud fuera de muestra.** Las reglas se ajustaron con estas mismas 10 solicitudes, así que su 95 % es
  optimista. Hacen falta solicitudes nuevas con sus etiquetas.
- **Lo que una persona aceptaría.** Las etiquetas piden la frase literal; una paráfrasis correcta cuenta como error. Lo
  que el solicitante acepta o corrige se mide en la sesión de evaluación (`docs/EVALUACION.md`).

## Decisión

Se mantiene Haiku (D-003) mientras las etiquetas estén en borrador. Con estas cifras DeepSeek queda mejor en precisión,
exhaustividad y costo. Si se confirma con las etiquetas revisadas, el equipo decide si cambia `LLM_MODEL`, sopesando la
política de datos del proveedor. Una mejora independiente del modelo es no pedirle al LLM los campos opcionales, donde
está la mayoría de sus errores.
