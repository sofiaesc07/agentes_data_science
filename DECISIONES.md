# Decisiones técnicas

Cada decisión registra su contexto, las alternativas consideradas y su justificación.

## D-001: flujo de Git y puerta de calidad

**Fecha:** 2026-12-03

**Contexto:** dos personas trabajan sobre el repositorio de Sofía y hay dos entregas cercanas. Hace falta una versión
presentable en todo momento y que quede claro qué cambió cada quien.

**Decisión:** `main` recibe cambios solo desde `develop`, y `develop` solo desde ramas cortas, siempre por PR. La última
versión anterior al trabajo conjunto queda en la etiqueta `v1.0.0`. El workflow *Verificar* reemplaza a `ci.yml`:
conserva sus pruebas, el build del frontend y la imagen, y agrega formato, lint, finales de línea, auditoría de
dependencias y las reglas de ramas y commits. Los commits anteriores no se reescriben.

**Alternativas:**

| Alternativa | A favor | En contra |
|---|---|---|
| `develop` con ramas cortas (elegida) | Se avanza sin tocar `main` y Sofía revisa por entrega | `develop` puede alejarse de `main` si dura mucho |
| Ramas cortas directo a `main` | Más simple | Cada PR espera la revisión de Sofía o `main` cambia sin ella |
| Repositorio limpio aparte | Historial nuevo | Duplica la fuente de verdad y separa los commits de Sofía |

**Justificación:** `develop` dura unos días y mantiene una versión presentable. `ruff` empieza solo con los archivos
nuevos, porque el código anterior no seguía este formato y reformatearlo ahora mezclaría la autoría. El mínimo de
cobertura es 85 %, con 89 % medido al crear el flujo. No se activa Dependabot hasta pasar las entregas.

## D-002: Containerfile y compose.yaml

**Fecha:** 2026-12-04

**Contexto:** el equipo trabaja con Podman, el hackathon pide un "Dockerfile propio" que se levante con un solo comando
y la demo puede hacerse en OpenShift.

**Decisión:** la imagen se define en `Containerfile` y el servicio en `compose.yaml`, que indica
`dockerfile: Containerfile`. Las imágenes base llevan el registro completo (`docker.io/library/...`), el healthcheck vive
en `compose.yaml` y los datos son del grupo 0 con `g=u` para correr con un UID al azar. CI levanta la app con
`docker compose` y prueba que responda.

**Alternativas:**

| Alternativa | A favor | En contra |
|---|---|---|
| `Containerfile` y `compose.yaml` (elegida) | Nombres neutros que leen Podman, Docker y OpenShift | El enunciado dice "Dockerfile"; se aclara en el README |
| `Dockerfile` y `docker-compose.yml` | Coincide literalmente con el enunciado | Atado a la nomenclatura de Docker |
| Ambos archivos | Cubre las dos lecturas | Dos fuentes que mantener iguales |

**Justificación:** Podman y Docker construyen el mismo `Containerfile` y el mismo `compose.yaml`, lo que se verificó con
los dos. Podman ignora `HEALTHCHECK` en imágenes OCI, por eso el healthcheck está en compose.

## D-003: modelo del LLM

**Fecha:** 2026-12-04

**Contexto:** el hackathon pide justificar el modelo con evidencia. Se compararon cuatro modelos de OpenRouter con el
flujo completo sobre las 10 solicitudes de ejemplo (`docs/COMPARACION_MODELOS.md`, registrado en MLflow).

**Decisión:** se mantiene `anthropic/claude-haiku-5.5`, sin razonamiento extendido.

**Alternativas:**

| Alternativa | A favor | En contra |
|---|---|---|
| `anthropic/claude-haiku-5.5` (elegida) | Más propuestas para confirmar (33) y 10 preguntas convertidas en confirmaciones | La mayor proporción descartada (33 %) |
| `deepseek/deepseek-v4-flash` | Un tercio del costo y 30 % descartado | Menos propuestas (21); el proveedor y su política de datos pesan si se usan datos reales |
| `google/gemini-3.1-flash-lite` | El más rápido (1.46 s) | El más caro de los tres y menos confirmaciones (7) |
| `anthropic/claude-sonnet-5.5` | Modelo más capaz | Exige razonamiento y el agente lo desactiva; falló en las 10 |

**Justificación:** la cobertura no cambia entre modelos, porque lo no verificado no cuenta, y el costo de los tres es
menor a US$0.01 por las 10 solicitudes. Lo que decide es cuánto le ahorra al solicitante: Haiku convierte tantas
preguntas en confirmaciones como DeepSeek y propone más. Si la sesión de evaluación muestra que sus propuestas se
corrigen más que las de DeepSeek, se cambia `LLM_MODEL` y se vuelve a medir.


## D-004: cómo se mide la exactitud de la interpretación

**Fecha:** 2026-12-04

**Contexto:** la comparación de modelos (D-003) no medía cuántas propuestas son correctas, porque no había respuestas de
referencia. Sin eso, la elección del modelo y la sección de impacto se apoyan solo en métricas indirectas.

**Decisión:** `data_samples/etiquetas_referencia.yaml` dice, para cada campo de `SOL-01` a `SOL-10`, qué afirma la
solicitud, con frases literales del texto. `scripts/comparar_modelos.py` cuenta todo lo que propone el Agente 1, también
lo que queda por confirmar, y calcula por campo la precisión (propuestas que coinciden con una etiqueta) y la
exhaustividad (etiquetas que alguna propuesta recoge). Una propuesta coincide si contiene la frase con palabras
completas, sin importar mayúsculas ni tildes. Las cifras son preliminares mientras el archivo diga `estado: borrador`.

**Alternativas:**

| Alternativa | A favor | En contra |
|---|---|---|
| Frases literales y coincidencia por palabras (elegida) | Se revisa a mano en minutos y una prueba comprueba que cada frase está en su solicitud | No juzga si un resumen con otras palabras es correcto |
| Valor completo esperado por campo | Más estricto | Castiga diferencias de redacción que una persona aceptaría |
| Un LLM como juez | Acepta paráfrasis | Mide un modelo con otro y agrega costo y variación |

**Justificación:** el criterio es simple de explicar y de auditar. Su límite conocido es que las reglas se ajustaron
con estas mismas 10 solicitudes, así que su exactitud aquí es optimista; para una cifra fuera de muestra hacen falta
solicitudes nuevas con sus etiquetas (`docs/TRASPASO.md`).
