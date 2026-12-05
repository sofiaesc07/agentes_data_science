# Trazabilidad: propuesta ↔ código ↔ pruebas ↔ evidencia

✅ implementado y probado · 🟡 parcial / verificar · ⛔ depende del equipo

## A. Requerimientos del sistema (propuesta §5 y documento final §4)

| Requerimiento (propuesta) | Implementación | Pruebas | Evidencia | Estado |
|---|---|---|---|---|
| **Multiagente**: 4 agentes que se pasan JSON con esquema | `agent_1..3.py`, `agent_4_tracking.py`, `orchestrator.process_request`, `schemas.py` (`InterpretationOutput`, `ValidationOutput`, `SpecOutput`) | `test_flujo_completo_json_entre_agentes_y_bitacora` | `02_*.png`, `08_bitacora.png` | ✅ |
| **Gobernanza**: alcance por agente, valida entrada, rechaza y registra | `governance.py`, validación Pydantic en A2/A3, `TaskService._check_human` | `test_05_*`, `test_agente_1_rechaza_texto_que_no_es_solicitud`, `test_agente_2/3_rechaza_entrada_sin_esquema`, `test_herramienta_no_autorizada_en_ejecucion`, `test_solicitud_fuera_de_alcance_agente_4` (5), `test_15_*` (5), `test_agente_no_puede_cambiar_estado_directamente` | `07_rechazo_fuera_de_alcance.png` | ✅ |
| **Sin alucinaciones**: solo info de la solicitud o confirmada; faltantes → pregunta | Evidencia literal por elemento; fechas relativas/sin año = ambiguas; fuentes genéricas = por aclarar; LLM verificado | `test_evidencia_literal_en_cada_elemento`, `test_fechas_relativas_o_sin_anio_no_se_inventan`, `test_fuentes_genericas_generan_pregunta_y_no_cuentan`, `test_respuesta_con_fuente_aun_generica_sigue_pendiente`, `test_llm_alucinado_es_filtrado`, `test_06_*` | `02_*`, `03_*` | ✅ |
| **Bitácora**: entrada, salida, agente, herramientas, hora; consultable | `repositories/audit.py`, pantalla Bitácora + CSV | `test_04_*`, `test_redaccion_de_secretos_y_pii`, `test_bitacora_redacta_entradas_de_agentes`, `test_error_queda_en_bitacora` | `evidence/example_logs_redacted.csv` (demo) | ✅ |
| **Interfaz**: cargar solicitud, responder preguntas, revisar/aprobar ficha, ver pendientes | Web React (`frontend/`) + API (`src/api/`); Streamlit (`app.py`) se conserva | `tests/test_api.py` (9), `tests/test_ui_apptest.py` (5); drag & drop verificado con Playwright | `evidence/screenshots/01…16` | ✅ |
| **Construcción propia** | Flujo, validaciones, plantilla, bitácora y calendario en Python | — | Informe §7–8 | ⛔ contribuciones por integrante |

## B. Retroalimentación docente

| Comentario | Respuesta | Pruebas |
|---|---|---|
| Agente 4: ¿cómo se entera del estado? | Ronda registrada → en_progreso; respuesta registrada → completada + campo confirmado; aprobación de ficha → revisión completada | `test_ronda_respuesta_reproceso_y_aprobacion`, `test_consulta_estado_desde_historial`, `test_07_*` |
| Agente 4: ¿cómo hace el seguimiento? | Planificación al procesar + revisión con reglas → reprogramar recordatorios | `test_agente_4_reprograma_pregunta_vencida`, `test_seguimiento_registra_last_checked_y_bitacora`, `test_sin_actualizacion_reciente_avisa_sin_confirmacion` |
| Agente 4: ¿integración con el calendario? | Calendario propio sin traslapes + ICS; Google opcional | `test_aprobacion_crea_pendientes_con_recordatorio_sin_conflictos`, `tests/test_own_calendar.py`, `test_ics_calendario_propio`, `tests/test_google_calendar_mock.py` |
| Datos dummy realistas; fuentes creíbles | 10 solicitudes ficticias con fuentes de empresa real; Agente 2 rechaza «base de datos 1» / «fuente X» | `test_fuentes_creibles_vs_genericas` (7 casos), `test_fuentes_genericas_generan_pregunta_y_no_cuentan` |

## C. Métricas de la propuesta (§3)

| Métrica | Cálculo | Prueba | Estado |
|---|---|---|---|
| −60 % tiempo | `approved_at − received_at` vs. línea base | `test_metricas_del_sistema_desde_bd` | ⛔ faltan mediciones |
| ≥ 80 % cobertura v1 | `spec_versions.version = 1` contra la plantilla | `test_diez_casos_completo` | ⛔ faltan mediciones |
| ≤ 1 ronda | conteo de `clarification_rounds` | `test_metricas_del_sistema_desde_bd` | ⛔ |
| 100 % recordatorio, 0 conflictos | pendientes con evento / total; `find_conflicts` | `test_aprobacion_crea_pendientes_con_recordatorio_sin_conflictos` | ⛔ |
| Solo datos de evaluación con evidencia | excluye demo, no evaluación, línea base sin evidencia | `test_16_*`, `test_16b_*` | ✅ |

## D. Pruebas de infraestructura solicitadas

Persistencia (`test_01`), historial (`test_02`), transición inválida (`test_03`), zonas horarias (`test_13`, `test_13b`),
recarga del dashboard (`test_14`, UI), ICS (`test_09`), Google mock sin duplicados ni falso éxito (`test_10`, `test_11`),
sugerencia no aprobada sin efectos (`test_nada_se_crea_sin_aprobacion`). LLM: proveedor OpenRouter y respuesta vacía
(`tests/test_llm_adapter.py`), verificación por campo, propuestas por confirmar que no cuentan en la cobertura
(`tests/test_verificacion_llm.py`). Total: **155 pruebas**.

## E. Pendiente del equipo

Resultados de las 10 ejecuciones de evaluación (`docs/EVALUACION.md`) · contribuciones y uso de IA de cada
integrante · prueba real de Google Calendar o declararla como pendiente.
