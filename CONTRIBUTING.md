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
1. Cree una rama desde `main`: `git checkout -b feat/lectura-gmail`.
2. Haga cambios pequeños, con pruebas.
3. Antes de abrir el PR: `pytest -q` y `cd frontend && npm run build`, ambos en verde. Si cambió la interfaz, haga
   commit también de `frontend/dist`.
4. Revise que `git status` no incluya `.env`, `secrets/` ni `data/`.
5. Abra un Pull Request: GitHub Actions corre las pruebas, el build y la imagen Docker.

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
