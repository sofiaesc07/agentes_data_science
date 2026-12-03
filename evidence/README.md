# Evidencias

Aquí van solo evidencias auténticas.

| Archivo | Qué es | Datos |
|---|---|---|
| `screenshots/01…16_*.png` | Capturas de la app web real (FastAPI + React) corriendo en localhost, tomadas con `scripts/capture_web.py` el 02/12/2026. Incluye un drag & drop real que quedó guardado en la base | Solicitudes **demo ficticias** (`scripts/cargar_ejemplos.py`) |
| `example_logs_redacted.csv` | Extracto de `agent_runs` de esa sesión de demo | Demo ficticia |
| `measurements_template.csv` | Plantilla de línea base con 10 filas **vacías** | Vacía |
| `pytest_output.txt` | Salida de `pytest -q` al construir | — |

## Pendiente del equipo

1. Registrar SOL-01…SOL-10 como **de evaluación** en una base limpia (`data/app.db`), procesarlas, responder las
   preguntas en el papel de solicitante y aprobar las fichas.
2. Medir la línea base manual con las mismas 10 solicitudes (tiempo, rondas, % de campos, pendientes sin seguimiento)
   y registrarla con evidencia.
3. Exportar la bitácora y repetir las capturas con esas solicitudes.

Columnas de la plantilla: `case_id` (igual al de la solicitud) · `case_type` · `metric` (`tiempo_horas`,
`rondas_aclaracion`, `cobertura_pct`, `pendientes_sin_seguimiento`) · `value` · `person` · `measured_at_local`
(`AAAA-MM-DDTHH:MM`) · `source_evidence` · `notes` · `is_real_data` (`true` solo si la medición es real).
