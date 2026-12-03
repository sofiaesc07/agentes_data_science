"""Ejecuta una revisión del Agente 4 desde la línea de comandos (sin Streamlit).

Sirve para programarla con el Programador de tareas de Windows (ver docs/LIMITATIONS.md).
Solo genera hallazgos y propuestas; NO cambia estados ni publica eventos.
Uso:  py scripts/run_tracking.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.container import build_container  # noqa: E402


def main() -> int:
    c = build_container()
    r = c.orchestrator.tracking("tarea_programada_cli")
    print(r.data.get("summary", r.message))
    print(f"Propuestas nuevas: {len(r.proposal_ids)} · correlación {r.correlation_id}")
    return 0 if r.outcome == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
