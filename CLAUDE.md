# Clarifica

Sistema multiagente que convierte solicitudes de negocio en fichas técnicas. Se presenta en *Data Science at Work* y en
*Product Development*. `README.md` explica cómo ejecutarlo y `CONTRIBUTING.md` cómo contribuir.

## Flujo de Git

- `main` siempre funciona y solo recibe, por PR desde `develop`, lo que Sofía aprueba.
- `develop` es el trabajo conjunto. Cada cambio entra por PR desde una rama corta, con los checks de *Verificar*
  (`calidad`, `pytest`, `frontend`, `imagen` y `flujo`) en verde. Audrick aprueba el merge, con *merge commit* y
  borrando la rama corta. `develop` no se borra.
- Ramas `tipo/descripcion-corta`, con tipo `feat`, `fix`, `chore`, `docs`, `test`, `ci` o `refactor`.
- Commits pequeños y de un solo propósito, en español, con el formato `tipo: descripción`: hasta 72 caracteres, sin
  punto final y sin `fixup!` ni `WIP`.
- `tools/flujo_git.py` revisa ramas, commits y finales de línea en CI y en los hooks de `.githooks/` (se activan una vez
  con `git config core.hooksPath .githooks`). Nunca se usa `--no-verify`.
- `python tools/verificar.py` se corre antes de cada push.
- Cada PR cubre un solo tema y llena la plantilla.
- Etiquetas: `v1.0.0` es la última versión de Sofía antes del trabajo conjunto; `entrega-dsaw` y `entrega-hackathon`
  marcan lo entregado en cada curso.

## Datos y credenciales

- Solo solicitudes ficticias. Nada de datos reales, `.env`, `secrets/` ni `data/` en Git.
- Las claves llegan por `.env`, documentado en `.env.example`, y nunca se imprimen.

## Documentación

- Cada decisión técnica va en `DECISIONES.md`, con contexto, alternativas y justificación.
