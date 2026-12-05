# Clarifica

Sistema multiagente que convierte solicitudes de negocio en fichas técnicas. Se presenta en *Data Science at Work*
(documento final el 6/12/2026, 11:59 p.m., y pitch del 7 al 11/12) y en el hackathon de *Product Development*. Equipo:
Ana Sofía Escobar y Audrick Veliz. `README.md` explica cómo ejecutarlo y `CONTRIBUTING.md` cómo contribuir.

El estado del proyecto y los pendientes de cada quien están en `docs/TRASPASO.md`:

@docs/TRASPASO.md

## Límites

- No inventar cifras. Lo que no se ha medido queda como pendiente (`\pendiente{...}` en el documento).
- Solicitudes ficticias pero realistas. Las fuentes deben existir en una empresa ("tabla de facturación del ERP",
  "historial de tickets del CRM"); "base de datos 1" o "fuente X" no cuentan como fuente.
- Publicar, desplegar o integrar un PR requiere el visto bueno de quien está trabajando en la sesión.
- Nadie entrega código que no pueda explicar: los dos integrantes defienden cualquier parte.

## Retroalimentación que el sistema debe responder

- Agente 4: cómo da seguimiento, cómo se integra con el calendario y cómo se entera del estado de cada tarea.
- Datos: no hace falta usar datos reales, pero los ejemplos deben tener sentido dentro de una empresa.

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
- Dependabot abre PR semanales hacia `develop`; el job `flujo` no los revisa porque usan su propio formato.
- Etiquetas: `v1.0.0` es la última versión de Sofía antes del trabajo conjunto; `entrega-dsaw` y `entrega-hackathon`
  marcan lo entregado en cada curso.

## Datos y credenciales

- Solo solicitudes ficticias. Nada de datos reales, `.env`, `secrets/` ni `data/` en Git.
- El repositorio es público: enunciados, carnés y otros datos personales no van en Git. Los carnés del documento viven
  en `docs/documento_final/datos_portada.tex`, que está ignorado.
- Las claves llegan por `.env`, documentado en `.env.example`, y nunca se imprimen.

## Contenedores

- `Containerfile` y `compose.yaml`. Compose declara `dockerfile: Containerfile` para que `docker compose up` funcione
  igual que `podman compose up`.
- Imágenes con nombre completo (`docker.io/library/...`), porque Podman no asume un registro.
- Sin root y sin UID fijo: los directorios con escritura son del grupo 0 con `g=u` (OpenShift asigna un UID al azar).
- OpenShift es un extra en `deploy/openshift/`. Nada del flujo con Compose depende de él.

## Código

Antes de escribir, leer lo que toca el cambio y a quién más afecta. Tomar la primera opción que resuelva todo:

1. No hacerlo, si nadie lo pidió.
2. Usar lo que ya existe en el repositorio, a su estilo.
3. Biblioteca estándar o la plataforma.
4. Una dependencia ya instalada. Ninguna nueva por unas pocas líneas.
5. El mínimo código que funcione y se lea de un vistazo.

- Sin abstracciones, opciones ni configuración "para después". Borrar es mejor que agregar.
- Los errores se corrigen en la causa, después de revisar todos los que llaman a la función.
- La lógica nueva no trivial lleva una prueba pequeña.
- Un atajo con límite conocido se anota: `atajo: <límite>, <cuándo cambiarlo>`.
- No se recorta la validación de entradas, el manejo de errores que evita perder datos, la seguridad ni la
  accesibilidad.
- Comentarios: el porqué que el código no muestra, en una línea o dos. Sin separadores decorativos, emojis, pasos
  numerados, TODO vagos ni docstrings que repiten la firma.

## Diseño

La app es una herramienta de trabajo: primero que se entienda y se complete la tarea, después la expresión.

- Toda decisión visual tiene una razón. "Se ve moderno" no es una.
- Nada de relleno: sin degradados morados, brillos, vidrio, texto en degradado, barra lateral de color en tarjetas
  redondeadas, antetítulos sobre los títulos, emojis como iconos ni tarjetas dentro de tarjetas.
- Todo control funciona o no existe. Ninguna cifra o testimonio sin respaldo.
- Estados completos: vacío, cargando, error, deshabilitado, hover y foco de teclado.
- Contraste de al menos 4.5:1 en texto (3:1 en texto grande). Texto corrido de 65 a 75 caracteres por línea.
- Color con función: estado, selección y series de datos.
- Números en tablas con `tabular-nums`. Plurales correctos. Los errores dicen qué pasó y cómo seguir.
- Los botones nombran su acción. Textos en el idioma del producto, sin frases de mercadeo.
- Movimiento solo si explica algo: menos de 300 ms, `ease-out` al entrar, nunca `transition: all` ni `scale(0)`. Solo
  `transform` y `opacity`. Nada animado en acciones de teclado. Respetar `prefers-reduced-motion`.
- Revisar la pantalla ya renderizada en escritorio y móvil, en claro y oscuro, antes de darla por lista.

Reglas adaptadas de [ponytail](https://github.com/DietrichGebert/ponytail) (MIT),
[anti-slop](https://github.com/miqdadbadjuber/anti-slop) (MIT), [impeccable](https://github.com/pbakaus/impeccable)
(Apache 2.0) y [emilkowalski/skills](https://github.com/emilkowalski/skills) (MIT).

## Documentación

- Cada decisión técnica va en `DECISIONES.md`, con contexto, alternativas y justificación.
- El documento final está en `docs/documento_final/`. Se compila con `latexmk -pdf documento_final.tex`.
