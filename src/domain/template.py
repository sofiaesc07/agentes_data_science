"""Carga y consulta de la plantilla YAML de la ficha técnica."""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

from src.config import BASE_DIR

TEMPLATE_PATH = BASE_DIR / "templates" / "ficha_requerimiento.yaml"


@dataclass(frozen=True)
class TemplateField:
    clave: str
    etiqueta: str
    obligatorio: bool
    tipo: str
    pregunta: str
    aliases: tuple[str, ...] = ()
    marcadores: tuple[str, ...] = ()
    opciones: tuple[str, ...] = ()


@dataclass(frozen=True)
class Template:
    nombre: str
    version: int
    campos: tuple[TemplateField, ...] = field(default_factory=tuple)

    def get(self, clave: str) -> TemplateField:
        for c in self.campos:
            if c.clave == clave:
                return c
        raise KeyError(clave)

    @property
    def obligatorios(self) -> list[TemplateField]:
        return [c for c in self.campos if c.obligatorio]

    @property
    def claves(self) -> list[str]:
        return [c.clave for c in self.campos]


def _load(path: Path) -> Template:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    campos = []
    for c in raw["campos"]:
        campos.append(TemplateField(
            clave=c["clave"], etiqueta=c["etiqueta"], obligatorio=bool(c.get("obligatorio", False)),
            tipo=c.get("tipo", "texto"), pregunta=c.get("pregunta", f"Indique {c['etiqueta']}"),
            aliases=tuple(c.get("aliases", [])), marcadores=tuple(c.get("marcadores", [])),
            opciones=tuple(c.get("opciones", [])),
        ))
    claves = [c.clave for c in campos]
    if len(claves) != len(set(claves)):
        raise ValueError("Claves duplicadas en la plantilla")
    return Template(nombre=raw["nombre"], version=int(raw.get("version", 1)), campos=tuple(campos))


@lru_cache(maxsize=4)
def load_template(path: str | None = None) -> Template:
    return _load(Path(path) if path else TEMPLATE_PATH)
