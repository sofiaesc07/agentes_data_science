"""Compara modelos de OpenRouter procesando las 10 solicitudes de ejemplo con el flujo completo.

Cada modelo corre en una base desechable. Se guarda una fila por modelo en
evidence/comparacion_modelos.csv y, si MLFLOW_TRACKING_URI está definida, un run de MLflow.

Uso (con LLM_API_KEY de OpenRouter en .env):
    python scripts/comparar_modelos.py anthropic/claude-haiku-5.5 google/gemini-3.1-flash-lite

Sin etiquetas de referencia no hay exactitud: las métricas de calidad son las que el sistema
ya verifica. Una propuesta descartada es un error del modelo que las reglas atraparon; una por
confirmar aún depende de una persona.
"""

from __future__ import annotations

import csv
import os
import statistics
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from src.config import get_settings  # noqa: E402
from src.container import build_container  # noqa: E402
from src.services.request_service import RequestCreate  # noqa: E402

MUESTRAS = sorted((RAIZ / "data_samples" / "solicitudes").glob("SOL-*.txt"))
SALIDA = RAIZ / "evidence" / "comparacion_modelos.csv"
CAMPOS = [
    "modelo",
    "solicitudes",
    "fallos_llm",
    "cobertura_media",
    "preguntas",
    "confirmaciones",
    "aceptados_verificados",
    "por_confirmar",
    "descartados",
    "segundos_media",
    "costo_usd",
]


def medir(modelo: str) -> dict:
    (RAIZ / "data").mkdir(exist_ok=True)
    # data/ está fuera de Git; en Windows SQLite puede retener el archivo al limpiar.
    with tempfile.TemporaryDirectory(dir=RAIZ / "data", ignore_cleanup_errors=True) as tmp:
        s = replace(
            get_settings(),
            llm_provider="openrouter",
            llm_model=modelo,
            database_url=f"sqlite:///{Path(tmp) / 'comparacion.db'}",
            google_enabled=False,
        )
        c = build_container(s)
        fila = dict.fromkeys(CAMPOS, 0) | {"modelo": modelo, "solicitudes": len(MUESTRAS)}
        coberturas, segundos, costo = [], [], 0.0
        for f in MUESTRAS:
            texto = f.read_text(encoding="utf-8")
            r = c.requests.create(
                RequestCreate(raw_text=texto, case_id=f.stem, is_demo=True), "comparacion"
            )
            c.orchestrator.llm.last_usage = {}
            inicio = time.perf_counter()
            d = c.orchestrator.process_request(r.id, "comparacion").data
            segundos.append(time.perf_counter() - inicio)
            costo += c.orchestrator.llm.last_usage.get("cost") or 0
            interp, preguntas = d["interpretacion"], d["validacion"]["preguntas"]
            del_llm = [
                e for els in interp["elementos"].values() for e in els if e["metodo"] == "llm"
            ]
            coberturas.append(d["ficha"]["cobertura_pct"])
            fila["fallos_llm"] += interp["modo"] != "reglas+llm_verificado"
            fila["preguntas"] += len(preguntas)
            fila["confirmaciones"] += sum(q["pregunta"].startswith("Sobre «") for q in preguntas)
            fila["aceptados_verificados"] += sum(not e["ambiguo"] for e in del_llm)
            fila["por_confirmar"] += sum(e["ambiguo"] for e in del_llm)
            fila["descartados"] += len(interp.get("descartados_llm", []))
        fila["cobertura_media"] = round(statistics.mean(coberturas), 1)
        fila["segundos_media"] = round(statistics.mean(segundos), 2)
        fila["costo_usd"] = round(costo, 6)
        return fila


def registrar_en_mlflow(fila: dict) -> None:
    import mlflow

    mlflow.set_experiment("clarifica-comparacion-modelos")
    with mlflow.start_run(run_name=fila["modelo"]):
        mlflow.log_params({"modelo": fila["modelo"], "solicitudes": fila["solicitudes"]})
        mlflow.log_metrics({k: v for k, v in fila.items() if k not in ("modelo", "solicitudes")})


def main() -> int:
    modelos = sys.argv[1:] or [get_settings().llm_model]
    if not get_settings().llm_api_key:
        sys.exit("Falta LLM_API_KEY en .env")
    filas = []
    for m in modelos:
        print(f"Procesando las {len(MUESTRAS)} solicitudes con {m}…", flush=True)
        filas.append(medir(m))
        if os.getenv("MLFLOW_TRACKING_URI"):
            registrar_en_mlflow(filas[-1])
    with SALIDA.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS, lineterminator="\n")
        w.writeheader()
        w.writerows(filas)
    for fila in filas:
        print(fila)
    print(f"Guardado en {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
