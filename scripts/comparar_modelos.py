"""Compara modelos de OpenRouter procesando las 10 solicitudes de ejemplo con el flujo completo.

Cada modelo corre en una base desechable. Se guarda una fila por modelo en
evidence/comparacion_modelos.csv, la exactitud por campo en evidence/exactitud_por_campo.csv y,
si MLFLOW_TRACKING_URI está definida, un run de MLflow. "reglas" corre sin LLM y no necesita clave.

Uso (con LLM_API_KEY de OpenRouter en .env):
    python scripts/comparar_modelos.py reglas anthropic/claude-haiku-5.5 deepseek/deepseek-v4-flash

La precisión y la exhaustividad se miden contra data_samples/etiquetas_referencia.yaml y cuentan
todo lo que el Agente 1 propone, también lo que queda por confirmar. Una propuesta descartada es
un error del modelo que las reglas atraparon.
"""

from __future__ import annotations

import csv
import os
import statistics
import sys
import tempfile
import time
from collections import Counter
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from src.config import get_settings  # noqa: E402
from src.container import build_container  # noqa: E402
from src.domain.referencia import cargar_etiquetas, contar, metricas  # noqa: E402
from src.services.request_service import RequestCreate  # noqa: E402

MUESTRAS = sorted((RAIZ / "data_samples" / "solicitudes").glob("SOL-*.txt"))
SALIDA = RAIZ / "evidence" / "comparacion_modelos.csv"
SALIDA_CAMPOS = RAIZ / "evidence" / "exactitud_por_campo.csv"
SIN_LLM = "reglas"
CAMPOS = [
    "modelo",
    "solicitudes",
    "fallos_llm",
    "cobertura_media",
    "precision",
    "exhaustividad",
    "preguntas",
    "confirmaciones",
    "aceptados_verificados",
    "por_confirmar",
    "descartados",
    "segundos_media",
    "costo_usd",
]


def medir(modelo: str, etiquetas: dict) -> tuple[dict, dict[str, Counter]]:
    (RAIZ / "data").mkdir(exist_ok=True)
    # data/ está fuera de Git; en Windows SQLite puede retener el archivo al limpiar.
    with tempfile.TemporaryDirectory(dir=RAIZ / "data", ignore_cleanup_errors=True) as tmp:
        s = replace(
            get_settings(),
            llm_provider="none" if modelo == SIN_LLM else "openrouter",
            llm_model=modelo,
            database_url=f"sqlite:///{Path(tmp) / 'comparacion.db'}",
            google_enabled=False,
        )
        c = build_container(s)
        fila = dict.fromkeys(CAMPOS, 0) | {"modelo": modelo, "solicitudes": len(MUESTRAS)}
        coberturas, segundos, costo = [], [], 0.0
        por_campo: dict[str, Counter] = {}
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
            for campo, n in contar(interp["elementos"], etiquetas[f.stem]).items():
                por_campo[campo] = por_campo.get(campo, Counter()) + n
            coberturas.append(d["ficha"]["cobertura_pct"])
            fila["fallos_llm"] += modelo != SIN_LLM and interp["modo"] != "reglas+llm_verificado"
            fila["preguntas"] += len(preguntas)
            fila["confirmaciones"] += sum(q["pregunta"].startswith("Sobre «") for q in preguntas)
            fila["aceptados_verificados"] += sum(not e["ambiguo"] for e in del_llm)
            fila["por_confirmar"] += sum(e["ambiguo"] for e in del_llm)
            fila["descartados"] += len(interp.get("descartados_llm", []))
        fila["cobertura_media"] = round(statistics.mean(coberturas), 1)
        fila["segundos_media"] = round(statistics.mean(segundos), 2)
        fila["costo_usd"] = round(costo, 6)
        fila |= metricas(sum(por_campo.values(), Counter()))
        return fila, por_campo


def registrar_en_mlflow(fila: dict, por_campo: dict[str, Counter], estado: str) -> None:
    import mlflow

    metricas_campo = {
        f"{m}_{campo}": v
        for campo, n in por_campo.items()
        for m, v in metricas(n).items()
        if v is not None
    }
    mlflow.set_experiment("clarifica-comparacion-modelos")
    with mlflow.start_run(run_name=fila["modelo"]):
        mlflow.log_params(
            {"modelo": fila["modelo"], "solicitudes": fila["solicitudes"], "etiquetas": estado}
        )
        mlflow.log_metrics(
            {k: v for k, v in fila.items() if k not in ("modelo", "solicitudes") and v is not None}
            | metricas_campo
        )


def guardar(filas: list[dict], campos: list[tuple[str, dict[str, Counter]]]) -> None:
    with SALIDA.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS, lineterminator="\n")
        w.writeheader()
        w.writerows(filas)
    with SALIDA_CAMPOS.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        conteos = ["propuestos", "correctos", "esperados", "encontrados"]
        w.writerow(["modelo", "campo", *conteos, "precision", "exhaustividad"])
        for modelo, por_campo in campos:
            for campo in sorted(por_campo):
                n, m = por_campo[campo], metricas(por_campo[campo])
                w.writerow(
                    [modelo, campo, *(n[k] for k in conteos), m["precision"], m["exhaustividad"]]
                )


def main() -> int:
    modelos = sys.argv[1:] or [get_settings().llm_model]
    if any(m != SIN_LLM for m in modelos) and not get_settings().llm_api_key:
        sys.exit("Falta LLM_API_KEY en .env")
    etiquetas = cargar_etiquetas()
    if etiquetas["estado"] != "revisado":
        print("Etiquetas en borrador: la precisión y la exhaustividad son preliminares.")
    filas, campos = [], []
    for m in modelos:
        print(f"Procesando las {len(MUESTRAS)} solicitudes con {m}…", flush=True)
        fila, por_campo = medir(m, etiquetas["solicitudes"])
        filas.append(fila)
        campos.append((m, por_campo))
        if os.getenv("MLFLOW_TRACKING_URI"):
            registrar_en_mlflow(fila, por_campo, etiquetas["estado"])
    guardar(filas, campos)
    for fila in filas:
        print(fila)
    print(f"Guardado en {SALIDA.relative_to(RAIZ)} y {SALIDA_CAMPOS.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
