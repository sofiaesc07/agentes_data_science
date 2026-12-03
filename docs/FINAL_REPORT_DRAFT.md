# Documento final — BORRADOR EDITABLE

> Data Science at Work · Sección V · Entrega: domingo 6 de diciembre de 2026, 11:59 p.m.
> Máximo 12 páginas más anexos. ⛔ = dato que aporta el equipo (no se inventa) · 📎 = evidencia a insertar.
> **No generar el PDF hasta completar todos los ⛔.**

**Proyecto:** Sistema multiagente para el análisis y estructuración de requerimientos de negocio
**Integrantes:** ⛔ · **Dueño de la tarea:** ⛔ (nombre, cargo y área)

---

## 1. Resumen ejecutivo

- **Tarea:** convertir solicitudes de negocio (correos, reuniones, documentos) en fichas técnicas completas para
  proyectos de Data Science. Hoy toma ⛔ h por solicitud y ⛔ rondas de aclaración; solo el ⛔ % de los campos
  obligatorios queda completo en la primera versión, y ⛔ pendientes vencen sin recordatorio.
- **Solución:** app web con cuatro agentes (interpretación, validación, especificación y seguimiento) que generan la
  ficha sobre una plantilla `.yaml`, preguntan solo lo que falta, rechazan fuentes genéricas y programan
  recordatorios sin conflictos en un calendario propio. Una persona aprueba todo.
- **Impacto medido** (n = ⛔ solicitudes): tiempo ⛔ → ⛔ h (⛔ %; meta −60 %); cobertura v1 ⛔ % (meta ≥ 80 %);
  rondas ⛔ (meta ≤ 1); pendientes con recordatorio ⛔ % con ⛔ conflictos (meta 100 % y 0).
- **Recomendación:** ⛔

## 2. Tarea y línea base

Proceso actual (propuesta §1): recibir la solicitud → identificar a mano problema, objetivo y resultado → redactar
preguntas y repetir → armar la ficha → dar seguimiento a pendientes por correo, notas o calendario personal.

**Línea base** (método de la propuesta §2): ⛔ valores y cómo se midieron.

**Cambios respecto a la propuesta (justificados):**
- *Datos:* en lugar de solicitudes reales se usaron 10 solicitudes ficticias pero realistas (`data_samples/`), por
  confidencialidad y con el aval del catedrático asistente (correo de A. Cazali). Mencionan fuentes que existirían en
  una empresa (tabla de facturación del ERP, historial de tickets del CRM, archivo de metas en Excel, etc.). Las
  mediciones de tiempo y rondas sí son reales ⛔ (describir cómo se simuló al solicitante).
- *Agente 4:* se precisó cómo conoce el estado, cómo hace el seguimiento y cómo usa el calendario, respondiendo a la
  retroalimentación docente (sección 3).
- *LLM:* ⛔ (se usó / no se usó; si no, el sistema corre con reglas deterministas y queda indicado en la interfaz).

## 3. Arquitectura

📎 Diagrama (`docs/architecture.mmd`).

| Agente | Rol | Entrada → salida | Herramientas |
|---|---|---|---|
| 1 Interpretación | Identifica problema, objetivos, resultados y demás campos, con evidencia literal | texto → `InterpretationOutput` | plantilla, reglas, LLM opcional |
| 2 Validación | Faltantes, fuentes genéricas, contradicciones, preguntas | → `ValidationOutput` | plantilla, catálogo de fuentes |
| 3 Especificación | Ficha con estado por campo y cobertura | → `SpecOutput` | plantilla |
| 4 Seguimiento | Pendientes con plazo y recordatorio sin conflictos; reprogramación | → propuestas | SQLite (lectura), calendario propio |

**Agente 4 (retroalimentación):**
- *¿Cómo se entera del estado?* Por lo que registra una persona en la app: ronda enviada (`en_progreso`), respuesta del
  solicitante (`completada`, con la respuesta como evidencia y el campo confirmado) y ficha aprobada. No lo deduce de
  fechas ni del calendario.
- *¿Cómo hace el seguimiento?* Planifica al procesar y revisa con «Actualizar seguimiento» o con la tarea programada.
  Propone reprogramar los recordatorios de preguntas sin respuesta.
- *¿Calendario?* Calendario propio (SQLite) en horario hábil, sin traslapes, exportable a `.ics`. Google es opcional.

**Intervención humana:** aprobar pendientes; registrar rondas y respuestas; corregir y aprobar la ficha (aprobar con
pendientes requiere marcarlo y queda registrado).
**Stack:** Python 3.11, Streamlit, SQLite/SQLAlchemy, Pydantic, PyYAML, icalendar, pytest.
**Costo:** ver `docs/COST_MODEL.md` ⛔.

## 4. Evidencia de los requerimientos

| Requerimiento | Evidencia |
|---|---|
| Multiagente y gobernanza | `src/agents/governance.py`; pruebas de rechazo (`tests/test_governance.py`); 📎 `07_rechazo_fuera_de_alcance.png` + extracto de bitácora `denegado` |
| Sin alucinaciones | SOL-08 → 8 preguntas, cobertura 33 % (📎 `02_*.png`); SOL-03 «base de datos 1 y fuente X» → por aclarar (📎 `03_*.png`); pruebas en `tests/test_requirements_flow.py` |
| Bitácora e interfaz | 📎 extracto **real** de la bitácora de las solicitudes de evaluación (Bitácora → CSV); 📎 capturas |
| Construcción propia | ⛔ |

📎 Salida de `py -m pytest -q` (al construir: 95 pasadas).

## 5. Impacto medido

⛔ **Pendiente.** Procesar las 10 solicitudes marcadas «de evaluación» y registrar la línea base manual en la
pantalla Impacto (o con `evidence/measurements_template.csv`).

| Métrica | Línea base | Sistema | Meta | ¿Cumple? |
|---|---|---|---|---|
| Tiempo para estructurar (h) | ⛔ | ⛔ | −60 % | ⛔ |
| Rondas de aclaración | ⛔ | ⛔ | ≤ 1 | ⛔ |
| Cobertura de obligatorios v1 | ⛔ | ⛔ | ≥ 80 % | ⛔ |
| Pendientes con recordatorio / conflictos | ⛔ | ⛔ | 100 % / 0 | ⛔ |

Si no se alcanza una meta, explicar por qué. Por ejemplo, las transcripciones desordenadas bajan la cobertura con
reglas sin LLM.

## 6. Plan de adopción

Usuario: ⛔. Pasos a producción: autenticación, LLM con anonimización previa, conector al canal real de solicitudes
(correo o tickets), feriados en el calendario, despliegue en un servidor interno. Riesgos: confidencialidad, calidad de
las transcripciones, dependencia de que se registren las respuestas. Costo y mantenimiento: ⛔.

## 7. Lecciones aprendidas y contribuciones

⛔

## 8. Uso de IA

⛔ Claude (Anthropic) se usó para ⛔ (p. ej., generar la base del código y la documentación; el equipo revisó,
probó y ajustó ⛔). Indicar si el sistema en ejecución usa LLM.

---

**Anexo A. Repositorio:** ⛔ URL ·
`py -m pip install -r requirements.txt; py -m pytest -q; py -m streamlit run app.py`
**Anexo B. Video (opcional):** ⛔
