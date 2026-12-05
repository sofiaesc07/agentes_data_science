# Comparación de modelos

Corrida del 4/12/2026 con `scripts/comparar_modelos.py`: el flujo completo sobre las 10 solicitudes de ejemplo, un
modelo a la vez, en bases desechables. Los resultados están en `evidence/comparacion_modelos.csv` y en MLflow
(experimento `clarifica-comparacion-modelos`).

```powershell
podman compose --profile mlflow up -d mlflow
```

```powershell
$env:MLFLOW_TRACKING_URI = "http://localhost:5000"; python scripts/comparar_modelos.py anthropic/claude-haiku-5.5 deepseek/deepseek-v4-flash
```

## Resultados

| Modelo | Fallos | Propuestas por confirmar | Descartadas por las reglas | Proporción descartada | s por solicitud | US$ por las 10 |
|---|---|---|---|---|---|---|
| `anthropic/claude-haiku-5.5` (actual) | 0 | 33 | 16 | 33 % | 2.00 | 0.0025 |
| `google/gemini-3.1-flash-lite` | 0 | 23 | 10 | 30 % | 1.46 | 0.0038 |
| `deepseek/deepseek-v4-flash` | 0 | 21 | 9 | 30 % | 2.11 | 0.0007 |
| `anthropic/claude-sonnet-5.5` | 10 | — | — | — | — | — |

- **Cobertura v1:** 73.3 % con los cuatro, igual que con solo reglas. Es lo esperado: lo que el LLM propone y las
  reglas no pueden verificar no cuenta hasta que una persona lo confirma.
- **Preguntas:** 32 con los cuatro. Lo que cambia es cuántas pasan de abiertas a confirmaciones: 10 con Haiku y
  DeepSeek, 7 con Gemini.
- **Sonnet 5.5 no funciona con el agente:** OpenRouter responde «Reasoning is mandatory for this endpoint and cannot be
  disabled», y el agente desactiva el razonamiento porque con él Haiku gastaba todos los tokens y no respondía.

## Lo que esta comparación no mide

No hay etiquetas de referencia, así que no mide cuántas propuestas son correctas. La proporción descartada es la parte
de las propuestas con cita que estaba en el campo equivocado y que las reglas atraparon; dice algo de la calidad, pero
no lo que una persona aceptaría. Eso se mide en la sesión de evaluación (`docs/EVALUACION.md`), con las confirmaciones
que el solicitante acepta o corrige.

## Decisión

Ver D-003 en `DECISIONES.md`.
