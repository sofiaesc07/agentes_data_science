"""Catálogo de fuentes de datos creíbles y verificación de especificidad.

Retroalimentación del catedrático asistente: una fuente debe ser algo que exista en una
empresa real ("la tabla de facturación del ERP", "el historial de tickets del CRM",
"el archivo mensual de metas por tienda en Excel"). "Base de datos 1" o "fuente X" no es
aceptable: el Agente de validación la marca como vaga y pide el sistema y objeto exactos.
"""
from __future__ import annotations

import re
import unicodedata

SYSTEMS = [
    "erp", "sap", "oracle", "dynamics", "crm", "salesforce", "hubspot", "core bancario", "core", "pos",
    "punto de venta", "data warehouse", "datawarehouse", "dwh", "datalake", "data lake", "lago de datos",
    "databricks", "power bi", "excel", "google sheets", "sharepoint", "onedrive", "sistema de nomina", "nomina",
    "wms", "sistema de inventario", "mesa de ayuda", "zendesk", "jira", "sistema de cobros", "app movil",
    "google analytics", "api", "ecommerce", "tienda en linea", "call center", "planilla",
]
OBJECTS = [
    "tabla", "vista", "historial", "archivo", "reporte", "maestro", "catalogo", "registro", "registros",
    "bitacora", "modulo", "hoja", "extracto", "transacciones", "facturacion", "facturas", "tickets", "inventario",
    "metas", "cartera", "pedidos", "ordenes", "visitas", "encuestas", "clientes", "ventas", "devoluciones",
    "cobros", "pagos", "movimientos", "presupuesto", "llamadas", "campanas",
]
_VAGUE = [
    # «base de datos 1», «fuente X», «tabla B». Se excluyen letras que son conjunciones/preposiciones (y, o, e, a, u).
    re.compile(r"\b(base de datos|base|bd|fuente|archivo|tabla|sistema|reporte|data)\s+(#?\d{1,2}|[b-df-np-tv-xz])\b(?![\w/])"),
    re.compile(r"\b(los datos de siempre|la data|la base de siempre|la informacion que ya tienen|datos internos|"
               r"la informacion disponible|lo que haya|donde esten los datos|los datos que tengan)\b"),
]
_FILE_EXT = re.compile(r"\.(xlsx|xls|csv|parquet|json|txt)\b")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def _has(words: list[str], text: str) -> str | None:
    for w in words:
        if re.search(rf"\b{re.escape(w)}\b", text):
            return w
    return None


def mentions_source(text: str) -> bool:
    n = norm(text)
    return bool(_has(SYSTEMS, n) or any(p.search(n) for p in _VAGUE) or _FILE_EXT.search(n))


def assess_source(text: str) -> tuple[bool, str]:
    """Devuelve (especifica, motivo)."""
    n = norm(text)
    for p in _VAGUE:
        if p.search(n):
            return False, "Nombre genérico: no identifica un sistema ni una tabla/archivo reales."
    system = _has(SYSTEMS, n)
    obj = _has(OBJECTS, n)
    if _FILE_EXT.search(n):
        return True, "Archivo identificado por nombre."
    if system and obj:
        return True, f"Sistema «{system}» y objeto «{obj}» identificados."
    if system:
        return False, f"Se menciona «{system}» pero no la tabla, vista o archivo."
    if obj:
        return False, f"Se menciona «{obj}» pero no el sistema de origen."
    return False, "No se reconoce sistema ni objeto de datos."


def vague_phrase(text: str) -> str | None:
    """Fragmento literal que hace vaga la fuente (p. ej. «base de datos 1»), o None."""
    n = norm(text)
    for p in _VAGUE:
        m = p.search(n)
        if m:
            return text[m.start():m.end()]
    return None
