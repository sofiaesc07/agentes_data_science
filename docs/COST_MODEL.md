# Modelo de costos

Distinción obligatoria: **E** = estimación · **R** = gasto realmente incurrido.

## Gastos incurridos durante el desarrollo (R)

| Concepto | Monto |
|---|---|
| Infraestructura | Q0: corre en la computadora del equipo, con Podman |
| LLM (OpenRouter, `anthropic/claude-haiku-5.5`) | Como máximo US$0.026: es todo el gasto de la clave el 4/12/2026 (UTC), día en que se hicieron todas las pruebas con el LLM |
| Google Calendar API | Q0: no se conectó una cuenta real |
| Asistente de IA usado para programar | Declarar en el informe según la suscripción que el equipo realmente use |

## Costo medido por ejecución (R)

Con las 10 solicitudes de ejemplo y el flujo actual (el LLM solo completa lo que las reglas no encontraron):

| Medida | Valor |
|---|---|
| Costo de las 10 solicitudes | US$0.0026, según el campo `cost` que OpenRouter devuelve en cada respuesta |
| Costo por solicitud procesada | Unos US$0.00026 |
| Tiempo por solicitud | De 1 a 2.7 s |
| Solicitudes completas | No llaman al LLM si no falta ningún campo |

Precios del catálogo público de OpenRouter el 3/12/2026 para `anthropic/claude-haiku-5.5`: US$0.10 por millón de
tokens de entrada y US$0.50 por millón de salida.

## Operación estimada (E)

| Concepto | Fórmula | Valor |
|---|---|---|
| LLM | `solicitudes/mes × procesamientos por solicitud × US$0.00026` | Con 5 solicitudes al mes (propuesta) y hasta 3 procesamientos cada una: menos de US$0.01 al mes |
| Resumen del Agente 4 | Una llamada por revisión con hallazgos | Del mismo orden que una solicitud; pendiente de medir |
| Infraestructura | Contenedor en un servidor existente u OpenShift | Q0 directo en un servidor existente |
| Google Calendar | Sin cargo directo por llamada en uso normal (confirmar cuotas en la consola) | Q0 |
| Mantenimiento | horas/mes × costo hora del responsable | Pendiente (definir responsable y tarifa interna) |

Cambiar de modelo es cambiar `LLM_MODEL`; el costo se vuelve a medir con el mismo procedimiento.
