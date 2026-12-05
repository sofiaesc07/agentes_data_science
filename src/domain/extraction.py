"""Extracción determinista (sin LLM) de elementos de una solicitud de negocio.

Principio: cada elemento extraído lleva su EVIDENCIA (fragmento literal del texto). Si algo
no aparece, no se extrae. Fechas relativas o sin año se marcan como ambiguas.
"""
from __future__ import annotations

import re
from datetime import date

from src.domain.sources import OBJECTS, assess_source, mentions_source, norm, vague_phrase
from src.domain.template import Template, TemplateField

MONTHS = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
          "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
_MONTH_RE = "|".join(MONTHS)

FREQ_PATTERNS = [
    ("única vez", r"\b(una sola vez|unica vez|por unica vez|puntual|solo una vez|one[- ]off)\b"),
    ("diaria", r"\b(diari[oa]s?|cada dia|todos los dias)\b"),
    ("semanal", r"\b(semanal(mente)?|cada semana|todos los (lunes|martes|miercoles|jueves|viernes))\b"),
    ("quincenal", r"\b(quincenal(mente)?|cada quincena)\b"),
    ("mensual", r"\b(mensual(mente)?|cada mes|cierre de cada mes|todos los meses)\b"),
    ("trimestral", r"\b(trimestral(mente)?|cada trimestre)\b"),
]
RELATIVE_DATE = re.compile(r"\b(lo antes posible|asap|cuanto antes|para ayer|la proxima semana|la otra semana|"
                           r"pronto|fin de mes|finales de mes|este mes|el proximo mes|manana|en estos dias|urgente)\b")
DATE_DMY = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
DATE_TEXT = re.compile(rf"\b(\d{{1,2}})\s+de\s+({_MONTH_RE})(?:\s+(?:de|del)\s+(\d{{4}}))?\b")
DEADLINE_HINT = re.compile(r"(para el|para|antes del|a mas tardar|fecha limite|fecha de entrega|entregar el|"
                           r"entrega|plazo|deadline|lo necesito|lo necesitamos)")
PERIOD_PATTERNS = [
    re.compile(r"\b(los |las )?(ultim[oa]s?)\s+(\d+|dos|tres|cuatro|seis|doce|veinticuatro|dieciocho)\s+(meses|anos|semanas|trimestres)\b"),
    re.compile(rf"\b(desde|de)\s+({_MONTH_RE})(\s+(de\s+)?\d{{4}})?\s+(a|hasta|al)\s+({_MONTH_RE})(\s+(de\s+)?\d{{4}})?\b"),
    re.compile(r"\b(desde|entre)\s+(el\s+)?(20\d\d)\s+(y|hasta|a)\s+(el\s+)?(20\d\d)\b"),
    re.compile(r"\b(ano|anos|ejercicio)\s+(20\d\d)(\s+y\s+20\d\d)?\b"),
    re.compile(r"\b(20\d\d)\s*-\s*(20\d\d)\b"),
]
VARIABLE_LEAD = re.compile(r"\b(variables|campos|columnas|indicadores|metricas|kpis|datos como|tales como)\b\s*(como|:|que son)?\s*", re.I)
SIGNOFF = re.compile(r"^\s*(saludos|atentamente|gracias|quedo atent[oa]|cordialmente|un saludo|feliz dia)\b", re.I)
AREA_RE = re.compile(r"\b(gerencia|area|departamento|direccion|jefatura)\s+(de\s+)?([a-zñ ]{3,40}?)(?=[,.;:\n()]|\s+(?:necesita|quiere|solicita|nos|no|para|esta|estan|tiene|tenemos)\b|$)")
SOURCE_CUE = re.compile(r"(salir de|sale de|salen de|sacar de|sacamos|esta en|estan en|desde|\busar\b|\busen\b|usando|tomar|"
                        r"extraer|fuente\b|del erp|del crm|del pos|del wms|se puede usar|pueden usar|a partir de|"
                        r"provienen|origen|disponibles en|informacion esta|datos estan|los datos|la informacion)")
DELIVERY_CUE = re.compile(r"(actualiz|entrega|reporte|dashboard|tablero|informe|listado|debe ser|lo ideal|verlo|"
                          r"presentacion|frecuencia|cada|todos los|analisis)")
NOT_OBJECTIVE = re.compile(r"^(lo necesit|la entrega|fecha|entrega|para el \d)")
REQUEST_SIGNALS = ["datos", "reporte", "informe", "analisis", "modelo", "dashboard", "tablero", "indicador",
                   "ventas", "clientes", "necesitamos", "queremos", "solicitud", "requerimiento", "proyecto",
                   "fuente", "tabla", "excel", "erp", "crm", "prediccion", "segment", "metrica", "kpi"]


def _el(campo, valor, evidencia, metodo, ambiguo=False, nota=""):
    return {"campo": campo, "valor": valor, "evidencia": evidencia.strip()[:400], "metodo": metodo,
            "ambiguo": ambiguo, "nota": nota}


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip(" -•*\t") for p in parts if p and p.strip(" -•*\t")]


def split_list(value: str) -> list[str]:
    items = re.split(r"\s*[,;]\s*|\s+y\s+(?=[a-záéíóúñ])|\n", value)
    return [i.strip(" .-•*") for i in items if i and i.strip(" .-•*")]


def is_business_request(text: str) -> bool:
    n = norm(text)
    if len(n.split()) < 8:
        return False
    return sum(1 for s in REQUEST_SIGNALS if s in n) >= 2


def parse_dates(fragment: str) -> list[tuple[str, date | None, bool]]:
    """Lista de (texto, fecha, ambigua). Sin año → ambigua (no se adivina el año)."""
    out = []
    n = norm(fragment)
    for m in DATE_DMY.finditer(n):
        d, mo, y = map(int, m.groups())
        try:
            out.append((m.group(0), date(y, mo, d), False))
        except ValueError:
            out.append((m.group(0), None, True))
    for m in DATE_ISO.finditer(n):
        y, mo, d = map(int, m.groups())
        try:
            out.append((m.group(0), date(y, mo, d), False))
        except ValueError:
            out.append((m.group(0), None, True))
    for m in DATE_TEXT.finditer(n):
        d, mon, y = m.group(1), m.group(2), m.group(3)
        if y:
            try:
                out.append((m.group(0), date(int(y), MONTHS[mon], int(d)), False))
            except ValueError:
                out.append((m.group(0), None, True))
        else:
            out.append((m.group(0), None, True))
    return out


def _source_items(sentence: str) -> list[str]:
    clauses = re.split(r"\s*[,;]\s*|\s+y\s+(?=(?:en\s+|de\s+)?(?:el|la|los|las|un|una|del|de la|tambien)\b)|\s+(?:ademas|tambien)\s+", sentence)
    items = []
    obj_re = "|".join(OBJECTS)
    for cl in clauses:
        if not mentions_source(cl):
            continue
        vp = vague_phrase(cl)
        if vp:
            items.append(vp)
            continue
        n = norm(cl)
        m = re.search(rf"\b((el|la|los|las|un|una)\s+)?({obj_re}|base de datos|base|fuente|bd)\b", n)
        start = m.start() if m else 0
        item = cl[start:].strip(" .:;")
        if len(item) < 4:
            item = cl.strip(" .:;")
        items.append(item[:160])
    return items


def extract(text: str, template: Template) -> dict:
    """Devuelve {elementos: {campo: [elemento,...]}, fuentes: [...], fechas_relativas: [...], es_solicitud}."""
    elementos: dict[str, list[dict]] = {c: [] for c in template.claves}
    alias_map = {}
    for f in template.campos:
        for a in f.aliases:
            alias_map[norm(a)] = f.clave
    used_lines: set[int] = set()
    lines = text.splitlines()

    # 1) Líneas con encabezado "Campo: valor"
    for i, raw in enumerate(lines):
        m = re.match(r"^\s*[-*•]?\s*([A-Za-zÁÉÍÓÚÑáéíóúñ ]{2,40})\s*:\s*(.+)$", raw)
        if not m:
            continue
        key = alias_map.get(norm(m.group(1)).strip())
        if not key:
            continue
        val = m.group(2).strip().rstrip(".")
        used_lines.add(i)
        if template.get(key).tipo == "fecha":
            ds = parse_dates(val)
            for txt, d, amb in ds:
                elementos[key].append(_el(key, d.isoformat() if d else txt, raw, "encabezado", ambiguo=amb,
                                          nota="fecha sin año: confirmar" if amb else ""))
            if not ds:
                elementos[key].append(_el(key, val, raw, "encabezado", ambiguo=True, nota="fecha no reconocida"))
            continue
        if template.get(key).tipo in ("lista", "lista_fuentes"):
            for item in split_list(val):
                elementos[key].append(_el(key, item, raw, "encabezado"))
        else:
            elementos[key].append(_el(key, val, raw, "encabezado"))

    # 2) Firma: nombre y cargo después de la despedida
    for i, raw in enumerate(lines):
        if SIGNOFF.match(raw):
            tail = [l.strip() for l in lines[i + 1:i + 4] if l.strip()]
            if tail:
                sig = " — ".join(tail[:2])
                # la firma (nombre y cargo) es más completa que el encabezado "De:"
                elementos["solicitante"].insert(0, _el("solicitante", sig, "\n".join(tail[:2]), "firma"))
            break

    # Área: búsqueda en todo el texto (incluye encabezados como "De: Nombre (Gerencia Comercial)")
    if not elementos["area_negocio"]:
        for raw in lines:
            m = AREA_RE.search(norm(raw))
            if m:
                frag = raw[m.start():m.end()].strip(" ,.()")
                elementos["area_negocio"].append(_el("area_negocio", frag, raw, "patron"))
                break

    body = "\n".join(l for i, l in enumerate(lines) if i not in used_lines)
    sentences = split_sentences(body)
    fuentes: list[dict] = []
    fechas_relativas: list[str] = []

    for s in sentences:
        n = norm(s)
        # Marcadores por campo
        for f in template.campos:
            if f.clave in ("objetivo", "resultado_esperado", "problema_negocio") and NOT_OBJECTIVE.search(n):
                continue
            if f.marcadores and any(re.search(rf"\b{re.escape(norm(mk))}", n) for mk in f.marcadores):
                if f.tipo == "lista":
                    elementos[f.clave].append(_el(f.clave, s, s, "marcador"))
                else:
                    elementos[f.clave].append(_el(f.clave, s, s, "marcador"))
        # Fuentes: solo frases que hablan del ORIGEN de los datos (no del destino, p. ej. "dashboard en Power BI")
        is_source_sentence = mentions_source(s) and (SOURCE_CUE.search(n) or vague_phrase(s))
        if is_source_sentence:
            for item in _source_items(s):
                fuentes.append({"texto": item, "evidencia": s})
        # Frecuencia (solo en frases sobre la entrega, no en descripciones de fuentes)
        for label, pat in FREQ_PATTERNS:
            if not is_source_sentence and DELIVERY_CUE.search(n) and re.search(pat, n):
                elementos["frecuencia_entrega"].append(_el("frecuencia_entrega", label, s, "patron"))
        # Periodo
        for pat in PERIOD_PATTERNS:
            m = pat.search(n)
            if m:
                elementos["periodo_analisis"].append(_el("periodo_analisis", s[m.start():m.end()].strip(" ."), s, "patron"))
                break
        # Fecha límite
        if DEADLINE_HINT.search(n):
            for txt, d, amb in parse_dates(s):
                elementos["fecha_limite"].append(_el("fecha_limite", d.isoformat() if d else txt, s, "patron",
                                                     ambiguo=amb, nota="fecha sin año: confirmar" if amb else ""))
            rel = RELATIVE_DATE.search(n)
            if rel and not parse_dates(s):
                fechas_relativas.append(rel.group(0))
                elementos["fecha_limite"].append(_el("fecha_limite", rel.group(0), s, "patron", ambiguo=True,
                                                     nota="fecha relativa: no se interpreta"))
        # Variables
        m = VARIABLE_LEAD.search(n)
        if m:
            rest = s[m.end():] if len(s) >= m.end() else ""
            for item in split_list(rest.split(".")[0]):
                if 2 <= len(item) <= 60:
                    elementos["variables_requeridas"].append(_el("variables_requeridas", item, s, "patron"))
        breakdown = re.findall(r"\bpor\s+([a-zñ]+(?:\s+de\s+[a-zñ]+)?)", n)
        if len(breakdown) >= 2:
            for b in breakdown:
                elementos["variables_requeridas"].append(_el("variables_requeridas", b, s, "patron",
                                                             nota="dimensión de desglose"))

    for f in fuentes:
        ok, motivo = assess_source(f["texto"])
        f["especifica"], f["motivo"] = ok, motivo
        elementos["fuentes_datos"].append(_el("fuentes_datos", f["texto"], f["evidencia"], "patron",
                                              ambiguo=not ok, nota="" if ok else motivo))
    # Fuentes por encabezado: evaluar también
    for e in elementos["fuentes_datos"]:
        if e["metodo"] == "encabezado":
            ok, motivo = assess_source(e["valor"])
            e["ambiguo"], e["nota"] = not ok, ("" if ok else motivo)

    # deduplicar por (valor normalizado)
    for k, lst in elementos.items():
        seen, out = set(), []
        for e in lst:
            key = norm(str(e["valor"]))
            if key in seen:
                continue
            seen.add(key)
            out.append(e)
        elementos[k] = out
    return {"elementos": elementos, "fechas_relativas": fechas_relativas, "es_solicitud": is_business_request(text)}


def check_llm_value(campo: TemplateField, valor: str, evidencia: str) -> tuple[str | None, str, bool]:
    """Revisa lo que propone el LLM contra los patrones de las reglas.

    Devuelve (motivo de rechazo, valor final, verificado). Lo aceptado pero no verificado, como el texto
    libre, queda como propuesta que una persona confirma.
    """
    nv, ne = norm(valor), norm(evidencia)
    if campo.clave == "frecuencia_entrega":
        label = next((label for label, pat in FREQ_PATTERNS if re.search(pat, ne)), None)
        if label is None:
            return "la cita no menciona una frecuencia de entrega", valor, False
        return None, label, True
    if campo.clave == "periodo_analisis":
        if not any(p.search(ne) for p in PERIOD_PATTERNS):
            return "la cita no describe un periodo de datos", valor, False
        return None, valor, True
    if campo.tipo == "opcion":
        opcion = next((o for o in campo.opciones if re.search(rf"\b{re.escape(norm(o))}\b", ne)), None)
        if opcion is None:
            return f"la cita no dice ninguna de las opciones ({', '.join(campo.opciones)})", valor, False
        return None, opcion, True
    if campo.clave == "fuentes_datos":
        ok, motivo = assess_source(valor)
        return (None, valor, True) if ok else (f"fuente genérica: {motivo}", valor, False)
    if campo.clave == "variables_requeridas":
        if mentions_source(nv):
            return "es una fuente de datos, no una variable", valor, False
        if vague_phrase(evidencia):
            return "la cita no nombra variables concretas", valor, False
    return None, valor, False
