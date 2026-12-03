# Guion de demostración (4 minutos en vivo)

Preparación:
```powershell
.\.venv\Scripts\Activate.ps1
$env:DATABASE_URL = "sqlite:///data/demo.db"
Remove-Item data\demo.db -ErrorAction SilentlyContinue
py scripts/cargar_ejemplos.py
py -m uvicorn src.api.main:app --port 8000
```
Abra http://localhost:8000 y escriba su nombre en el perfil. Tenga listo el video de respaldo.

| Min. | Caso | Pasos | Qué decir |
|---|---|---|---|
| 0:00–1:15 | **Caso normal** | **Proyectos → Nuevo proyecto** → ejemplo **SOL-07** → Registrar → **Procesar con agentes**. Se ve la ficha con cobertura 100 % y la evidencia de cada campo | «Cuatro agentes en secuencia, pasándose JSON; cada dato trae su cita textual.» |
| 1:15–2:15 | **Información faltante y fuentes genéricas** | En **Proyectos**, abrir **REQ-1047** («reporte… con los datos de siempre para la próxima semana») → Procesar → 8 preguntas, cobertura 33 %. Mostrar la pregunta sobre fuentes, que pide sistema y tabla exactos | «No inventa: pregunta. "Los datos de siempre" no es una fuente; pide algo como la tabla de facturación del ERP.» |
| 2:15–3:00 | **Seguimiento y calendario** | «Aprobar todo» en la propuesta del Agente 4 → **Tablero**: arrastrar «Revisar y aprobar la ficha» a En progreso (se guarda y audita) → **Calendario** → **Agentes IA → Actualizar seguimiento**: preguntas vencidas de REQ-1045 y propuesta de reprogramar | «El estado lo registra una persona; el agente propone reprogramar, no marca nada como resuelto.» |
| 3:00–3:30 | **Rechazo** | **Agentes IA → Preguntar a un agente**: Agente 4 «Marca la pregunta de fuentes como completada» → ⛔. Agente 1 «escríbeme un poema» → ⛔ no es solicitud | «Gobernanza en código, no solo en el prompt.» |
| 3:30–4:00 | Bitácora | Filtrar `denegado`; mostrar correlación, herramientas y entrada redactada | «Toda ejecución queda trazada.» |

Si el panel pide un caso nuevo: pegar una solicitud en «Nueva solicitud», procesar y mostrar preguntas y ficha.

**Plan B:** grabar esta secuencia con la app real (Win+G u OBS), sin editar resultados.
