# Instalación en Windows (PowerShell)

Requisitos: Python 3.11 o superior (`py --list` para ver versiones) y Git.

```powershell
cd C:\ruta\a\dsaw-agentes
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
Copy-Item .env.example .env
py -m pytest -q
py -m streamlit run app.py
```

## Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `Activate.ps1 cannot be loaded because running scripts is disabled` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y reabrir PowerShell |
| `py -3.11` no encontrado | Instale Python 3.11+ desde python.org (marque *Add to PATH*) o use `py -3.12` |
| `ZoneInfoNotFoundError: America/Guatemala` | `py -m pip install tzdata` (ya está en requirements) |
| El puerto 8501 está ocupado | `py -m streamlit run app.py --server.port 8502` |
| Quiero empezar de cero / actualicé desde la v0.1.0 | Cierre la app y borre la carpeta `data\` |

## Bases de datos

- Real: `data/app.db` (valor por defecto de `DATABASE_URL`).
- Demo (solicitudes ficticias): `$env:DATABASE_URL="sqlite:///data/demo.db"; py scripts/cargar_ejemplos.py`.
- Ambas están en `.gitignore`.

## Revisión programada del Agente 4 (opcional)

Programador de tareas de Windows → *Crear tarea básica* → acción *Iniciar un programa*:
- Programa: `C:\ruta\a\dsaw-agentes\.venv\Scripts\python.exe`
- Argumentos: `scripts\run_tracking.py`
- Iniciar en: `C:\ruta\a\dsaw-agentes`

Solo genera hallazgos y propuestas en la base; no cambia estados ni publica eventos. Si la computadora está apagada,
no corre.

## Capturas automáticas (opcional)

```powershell
py -m pip install -r requirements-dev.txt
py -m playwright install chromium
# con uvicorn corriendo en otra terminal (base demo):
py scripts\capture_web.py http://localhost:8000
```
