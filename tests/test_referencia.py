"""Exactitud contra las etiquetas de referencia."""

import re
from collections import Counter
from pathlib import Path

from src.domain.referencia import cargar_etiquetas, coincide, contar, metricas
from src.domain.sources import norm
from src.domain.template import load_template

MUESTRAS = Path(__file__).resolve().parents[1] / "data_samples" / "solicitudes"


def test_coincide_con_palabras_completas_sin_tildes():
    assert coincide("categoría", "Categoria")
    assert coincide("tabla de facturación del erp", "la tabla de facturación del ERP")
    assert not coincide("mes", "mensual")


def test_cuenta_precision_y_exhaustividad_por_campo():
    elementos = {
        "fuentes_datos": [{"valor": "tabla de pagos del core"}, {"valor": "archivo de metas"}],
        "objetivo": [{"valor": "Lo necesitamos lo antes posible"}],
    }
    esperado = {"fuentes_datos": ["tabla de pagos", "historial de llamadas"]}

    c = contar(elementos, esperado)

    assert c["fuentes_datos"] == Counter(propuestos=2, correctos=1, esperados=2, encontrados=1)
    assert metricas(c["objetivo"]) == {"precision": 0.0, "exhaustividad": None}
    assert metricas(Counter()) == {"precision": None, "exhaustividad": None}


def test_las_etiquetas_cubren_las_diez_muestras_y_citan_su_texto():
    etiquetas = cargar_etiquetas()
    claves = set(load_template().claves)

    assert set(etiquetas["solicitudes"]) == {f.stem for f in MUESTRAS.glob("SOL-*.txt")}
    for caso, campos in etiquetas["solicitudes"].items():
        texto = norm((MUESTRAS / f"{caso}.txt").read_text(encoding="utf-8"))
        assert set(campos) <= claves, caso
        for frases in campos.values():
            for f in frases:
                assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", f) or norm(f) in texto, (caso, f)
