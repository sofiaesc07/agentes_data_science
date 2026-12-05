"""Exactitud de la interpretación contra las etiquetas de referencia de data_samples/."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import yaml

from src.domain.sources import norm

ETIQUETAS = Path(__file__).resolve().parents[2] / "data_samples" / "etiquetas_referencia.yaml"


def cargar_etiquetas(path: Path = ETIQUETAS) -> dict:
    datos = yaml.safe_load(path.read_text(encoding="utf-8"))
    # YAML convierte 2026-12-18 en fecha; se compara como texto, igual que el valor del Agente 1.
    datos["solicitudes"] = {
        caso: {campo: [str(v) for v in valores] for campo, valores in campos.items()}
        for caso, campos in datos["solicitudes"].items()
    }
    return datos


def coincide(esperado: str, valor: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(norm(esperado))}(?!\w)", norm(valor)) is not None


def contar(elementos: dict[str, list[dict]], esperado: dict[str, list[str]]) -> dict[str, Counter]:
    """Por campo: propuestos, propuestos correctos, esperados y esperados encontrados."""
    out = {}
    for campo in set(elementos) | set(esperado):
        valores = [e["valor"] for e in elementos.get(campo, [])]
        frases = esperado.get(campo, [])
        out[campo] = Counter(
            propuestos=len(valores),
            correctos=sum(any(coincide(f, v) for f in frases) for v in valores),
            esperados=len(frases),
            encontrados=sum(any(coincide(f, v) for v in valores) for f in frases),
        )
    return out


def metricas(c: Counter) -> dict[str, float | None]:
    """Precisión: propuestas correctas. Exhaustividad: lo esperado encontrado. None sin base."""
    return {
        "precision": round(c["correctos"] / c["propuestos"], 3) if c["propuestos"] else None,
        "exhaustividad": round(c["encontrados"] / c["esperados"], 3) if c["esperados"] else None,
    }
