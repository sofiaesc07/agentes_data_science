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
