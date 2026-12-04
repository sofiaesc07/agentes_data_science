# Cómo contribuir

## Preparar el entorno
```bash
git clone https://github.com/USUARIO/agentes_data_science.git
cd agentes_data_science
python -m venv .venv && source .venv/bin/activate   # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
python scripts/cargar_ejemplos.py
uvicorn src.api.main:app --reload --port 8000
cd frontend && npm install && npm run dev            # http://localhost:5173
```

## Flujo de trabajo
1. Una sola vez, active los hooks: `git config core.hooksPath .githooks` y `pip install -r requirements-dev.txt`.
2. Cree una rama desde `develop`: `git switch develop && git pull && git switch -c feat/lectura-gmail`.
3. Haga cambios pequeños, con pruebas y commits `tipo: descripción` (ver `CLAUDE.md`).
4. Antes de abrir el PR: `python tools/verificar.py` y `cd frontend && npm run build`, ambos en verde. Si cambió la interfaz, haga
   commit también de `frontend/dist`.
5. Revise que `git status` no incluya `.env`, `secrets/` ni `data/`.
6. Abra un Pull Request hacia `develop`: GitHub Actions corre las revisiones, las pruebas, el build y una prueba de humo de la app con `docker compose`.
7. Por cada entrega, un PR de `develop` a `main` que aprueba Sofía. La entrega se marca con una etiqueta.

## Mapa del código
| Carpeta | Contenido |
|---|---|
| `src/agents/` | Los 4 agentes, el orquestador y la gobernanza (no les dé permisos de escritura) |
| `src/services/` | Reglas de negocio: solicitudes, tareas y estados, calendario propio, Google, aprobaciones, reportes |
| `src/domain/` | Plantilla YAML, extracción con evidencia, catálogo de fuentes |
| `src/api/` | FastAPI: delega en los servicios, no duplique lógica aquí |
| `frontend/src/pages/` | Una página por sección; `components/ui` contiene componentes estilo shadcn |
| `tests/` | pytest; `conftest.py` trae fixtures y un simulador de Google Calendar |

## Reglas que no se rompen
- Un agente **nunca** cambia estados ni crea eventos: propone, y una persona aprueba.
- El calendario no es fuente de estado.
- No se muestran cifras inventadas: si no hay datos, se muestra un estado vacío.
- Nada de secretos en el repositorio.
