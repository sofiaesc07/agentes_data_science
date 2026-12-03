# Modelo de costos

Distinción obligatoria: **E** = estimación · **R** = gasto realmente incurrido.

## Gastos incurridos durante el desarrollo (R)

| Concepto | Monto |
|---|---|
| Infraestructura (local) | Q0 — corre en la computadora del equipo |
| Llamadas LLM | Q0 — no se usó ninguna clave; modo demo determinista |
| Google Calendar API | Q0 — no se conectó; uso de la API sin costo directo para este volumen (verificar cuotas vigentes) |
| Asistente de IA usado para programar | Declarar en el informe según la suscripción que el equipo realmente use |

## Operación estimada (E)

| Concepto | Fórmula | Valor |
|---|---|---|
| Infraestructura | SQLite + Streamlit en una PC existente | Q0 directo |
| LLM (la propuesta lo prevé dentro de cada agente; hoy solo lo usa el Agente 1, opcional) | `ejecuciones/mes × (tokens_entrada × precio_entrada + tokens_salida × precio_salida)` | **Pendiente**: llenar con los precios oficiales vigentes del proveedor elegido y tokens medidos |
| Tokens por ejecución | Medir con `LLMAdapter.last_usage` tras activar el LLM | Pendiente de medición |
| Google Calendar | Sin cargo directo por llamada en uso normal (confirmar cuotas en la consola) | Q0 E |
| Mantenimiento | horas/mes × costo hora del responsable | Pendiente (definir responsable y tarifa interna) |

Ejemplo de cálculo (plantilla, **sin cifras inventadas**):
```
costo_LLM_mes = N_ejecuciones × (T_in × P_in + T_out × P_out)
N_ejecuciones = (capturas/día + revisiones/día) × días hábiles
```
No se incluyen precios porque deben tomarse de la página oficial del proveedor en la fecha del informe.
