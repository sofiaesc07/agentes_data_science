"""Carga solicitudes de ejemplo (ficticias pero realistas; marcadas is_demo=True, nunca cuentan para el impacto).

Uso (PowerShell, base separada):
    $env:DATABASE_URL="sqlite:///data/demo.db"; py scripts/cargar_ejemplos.py
Las solicitudes demo nunca cuentan para la medición de impacto.
"""
from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.container import build_container  # noqa: E402
from src.models import utcnow  # noqa: E402
from src.schemas import TaskEdit  # noqa: E402
from src.services.request_service import RequestCreate  # noqa: E402

ACTOR = "Coordinación DS"
SAMPLES = Path(__file__).resolve().parent.parent / "data_samples" / "solicitudes"


def main() -> None:
    c = build_container()
    if any(r.is_demo for r in c.requests.list()):
        print("Los ejemplos ya estaban cargados; no se duplican.")
        return
    now = utcnow()
    created = {}
    for sid, case, days_ago, approve_plan in [("SOL-01", "REQ-1042", 1, True), ("SOL-03", "REQ-1045", 6, True), ("SOL-08", "REQ-1047", 0, False)]:
        r = c.requests.create(RequestCreate(raw_text=(SAMPLES / f"{sid}.txt").read_text(encoding="utf-8"),
                                            case_id=case, received_at_utc=now - timedelta(days=days_ago),
                                            is_demo=True), ACTOR)
        res = c.orchestrator.process_request(r.id, ACTOR)
        if approve_plan and res.proposal_ids:
            c.approvals.approve(res.proposal_ids[0], ACTOR)
        created[sid] = r.id
    # SOL-03: se registra la ronda enviada y se simula que el plazo de respuesta ya venció (dato demo)
    preguntas = [t for t in c.requests.pendientes(created["SOL-03"]) if t.kind == "pregunta"]
    c.requests.record_round(created["SOL-03"], [t.id for t in preguntas], ACTOR)
    for t in c.requests.pendientes(created["SOL-03"]):
        if t.kind == "pregunta":
            c.tasks.edit_task(t.id, t.revision, TaskEdit(due_at_utc=now - timedelta(hours=20)), ACTOR)
    print("Datos de ejemplo cargados: REQ-1042 (completa), REQ-1045 (fuentes genéricas, preguntas vencidas), "
          "REQ-1047 (muy incompleta, propuesta del Agente 4 sin aprobar).")


if __name__ == "__main__":
    main()
