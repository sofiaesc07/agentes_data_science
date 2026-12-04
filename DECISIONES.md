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
