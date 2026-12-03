"""Medición de impacto con las 4 métricas de la propuesta. No fabrica datos.

- Valores del SISTEMA: se calculan desde la base de datos para solicitudes marcadas como
  «de evaluación» (is_evaluation=True) y aprobadas por una persona. Fuente: bitácora/tablas.
    tiempo_horas         = aprobación de la ficha − recepción de la solicitud
    rondas_aclaracion    = rondas registradas
    cobertura_pct        = cobertura de obligatorios de la ficha v1 (validada contra la plantilla .yaml)
    recordatorios        = % de pendientes con recordatorio + conflictos de horario
- LÍNEA BASE (proceso manual): se registra como medición con evidencia (no se teclea el valor del sistema).
- Las solicitudes demo (is_demo) y los datos de pytest nunca entran al cálculo.
Datos de entrada: según la retroalimentación del curso, se permiten solicitudes ficticias pero realistas;
lo que debe ser real es la MEDICIÓN (tiempos, rondas) hecha por el equipo.
"""
from __future__ import annotations

import csv
import io
import statistics
from dataclasses import dataclass, field
from datetime import datetime

from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select

from src.db import Database
from src.models import METRICS, CalendarEvent, ClarificationRound, Measurement, Request, SpecVersion, Task, utcnow
from src.repositories.audit import AuditRepository
from src.services import own_calendar

MIN_CASES = 10
TARGETS = {  # metas de la propuesta
    "tiempo_horas": "reducir ≥ 60 % vs. línea base",
    "rondas_aclaracion": "máximo 1 por solicitud",
    "cobertura_pct": "≥ 80 % en la primera versión",
    "recordatorios": "100 % de pendientes con recordatorio y 0 conflictos",
}
CSV_FIELDS = ["case_id", "case_type", "metric", "value", "person", "measured_at_local", "source_evidence", "notes",
              "is_real_data"]


class MeasurementIn(BaseModel):
    case_id: str = Field(min_length=1, max_length=80)
    case_type: str = Field(default="", max_length=80)
    method: str = "manual"
    metric: str = "tiempo_horas"
    value: float = Field(ge=0, lt=1e6)
    success: bool = True
    person: str = Field(default="", max_length=120)
    source_evidence: str = Field(default="", max_length=1000)
    measured_at: datetime | None = None
    notes: str = Field(default="", max_length=2000)
    is_real_data: bool = False

    @field_validator("method")
    @classmethod
    def _m(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in {"manual", "system"}:
            raise ValueError("method debe ser 'manual' o 'system'")
        return v

    @field_validator("metric")
    @classmethod
    def _metric(cls, v: str) -> str:
        if v not in METRICS:
            raise ValueError(f"métrica debe ser una de {METRICS}")
        return v


@dataclass
class MetricSummary:
    metric: str
    n: int
    baseline_mean: float | None
    system_mean: float | None
    change_pct: float | None
    target: str
    met: bool | None


@dataclass
class ImpactReport:
    status: str  # pendiente | insuficiente | completo
    n_cases: int
    system_rows: list[dict] = field(default_factory=list)
    summaries: list[MetricSummary] = field(default_factory=list)
    calendar_conflicts: int = 0
    excluded: list[dict] = field(default_factory=list)
    message: str = ""


class ImpactService:
    def __init__(self, db: Database, audit: AuditRepository):
        self.db = db
        self.audit = audit

    def add(self, m: MeasurementIn, actor: str) -> Measurement:
        with self.db.session() as s:
            row = Measurement(case_id=m.case_id, case_type=m.case_type, method=m.method, metric=m.metric, value=m.value,
                              success=m.success, person=m.person, source_evidence=m.source_evidence,
                              measured_at=m.measured_at or utcnow(), notes=m.notes, is_real_data=m.is_real_data)
            s.add(row)
        self.audit.record("impacto", "registrar_medicion", "ok",
                          {"case_id": m.case_id, "metric": m.metric, "real": m.is_real_data, "actor": actor},
                          {"id": row.id}, ["sqlite.measurements.insert"])
        return row

    def exclude(self, measurement_id: str, reason: str, actor: str) -> None:
        if not reason.strip():
            raise ValueError("Debe indicarse el motivo de exclusión")
        with self.db.session() as s:
            m = s.get(Measurement, measurement_id)
            m.excluded, m.exclusion_reason = True, reason
        self.audit.record("impacto", "excluir_medicion", "ok", {"id": measurement_id, "actor": actor}, reason, ["sqlite"])

    def list(self) -> list[Measurement]:
        with self.db.session() as s:
            return list(s.scalars(select(Measurement).order_by(Measurement.case_id, Measurement.metric)))

    # ------------------------------------------------------------------ sistema
    def system_rows(self) -> tuple[list[dict], list[dict], int]:
        rows, excluded = [], []
        with self.db.session() as s:
            reqs = list(s.scalars(select(Request).where(Request.is_evaluation.is_(True), Request.is_demo.is_(False))))
            for r in reqs:
                if r.status != "aprobada" or r.approved_at_utc is None:
                    excluded.append({"case_id": r.case_id, "motivo": f"ficha no aprobada (estado {r.status})"})
                    continue
                v1 = s.scalar(select(SpecVersion).where(SpecVersion.request_id == r.id, SpecVersion.version == 1))
                rounds = s.scalar(select(func.count()).select_from(ClarificationRound)
                                  .where(ClarificationRound.request_id == r.id)) or 0
                tasks = list(s.scalars(select(Task).where(Task.request_id == r.id)))
                with_rem = {e.task_id for e in s.scalars(select(CalendarEvent).where(CalendarEvent.request_id == r.id))}
                pct_rem = 100.0 * sum(1 for t in tasks if t.id in with_rem) / len(tasks) if tasks else None
                rows.append({"case_id": r.case_id or r.id[:8],
                             "tiempo_horas": round((r.approved_at_utc - r.received_at_utc).total_seconds() / 3600, 2),
                             "rondas_aclaracion": rounds, "cobertura_pct": v1.coverage_pct if v1 else None,
                             "pendientes": len(tasks), "pct_con_recordatorio": pct_rem,
                             "aprobada_con_pendientes": r.approved_with_pending})
            conflicts = len(own_calendar.find_conflicts(own_calendar.scheduled_events(s)))
        return rows, excluded, conflicts

    def baseline(self) -> tuple[dict[tuple[str, str], float], list[dict]]:
        base, excluded = {}, []
        for m in self.list():
            if m.method != "manual":
                continue
            if not m.is_real_data:
                excluded.append({"case_id": m.case_id, "motivo": f"línea base {m.metric}: no marcada como medición real"})
                continue
            if not m.source_evidence.strip():
                excluded.append({"case_id": m.case_id, "motivo": f"línea base {m.metric}: sin evidencia"})
                continue
            if m.excluded:
                excluded.append({"case_id": m.case_id, "motivo": f"excluida: {m.exclusion_reason}"})
                continue
            base.setdefault((m.case_id, m.metric), m.value)
        return base, excluded

    def compute(self) -> ImpactReport:
        rows, excl, conflicts = self.system_rows()
        base, excl_b = self.baseline()
        excluded = excl + excl_b
        if not rows:
            return ImpactReport("pendiente", 0, excluded=excluded, calendar_conflicts=conflicts,
                                message="PENDIENTE: no hay solicitudes de evaluación con ficha aprobada.")
        sums = []
        for metric in ("tiempo_horas", "rondas_aclaracion", "cobertura_pct"):
            sys_vals = [r[metric] for r in rows if r[metric] is not None]
            pairs = [(base[(r["case_id"], metric)], r[metric]) for r in rows
                     if (r["case_id"], metric) in base and r[metric] is not None]
            bm = statistics.mean(p[0] for p in pairs) if pairs else None
            sm = statistics.mean(sys_vals) if sys_vals else None
            pm = statistics.mean(p[1] for p in pairs) if pairs else None
            change = ((pm - bm) / bm * 100) if (bm and pm is not None) else None
            if metric == "tiempo_horas":
                met = (change is not None and change <= -60) if pairs else None
            elif metric == "rondas_aclaracion":
                met = all(v <= 1 for v in sys_vals) if sys_vals else None
            else:
                met = (sm >= 80) if sm is not None else None
            sums.append(MetricSummary(metric, len(pairs) if metric == "tiempo_horas" else len(sys_vals), bm, sm, change,
                                      TARGETS[metric], met))
        rem = [r["pct_con_recordatorio"] for r in rows if r["pct_con_recordatorio"] is not None]
        rem_mean = statistics.mean(rem) if rem else None
        sums.append(MetricSummary("recordatorios", len(rem), None, rem_mean, None, TARGETS["recordatorios"],
                                  (rem_mean == 100 and conflicts == 0) if rem_mean is not None else None))
        n = len(rows)
        status = "completo" if n >= MIN_CASES else "insuficiente"
        msg = ("Cálculo con solicitudes de evaluación aprobadas." if n >= MIN_CASES else
               f"Solo {n} solicitudes de evaluación aprobadas; la propuesta y la rúbrica piden {MIN_CASES}.")
        return ImpactReport(status, n, rows, sums, conflicts, excluded, msg)

    # ------------------------------------------------------------------ CSV
    @staticmethod
    def template_csv(rows: int = 10) -> str:
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(CSV_FIELDS)
        for _ in range(rows):
            w.writerow([""] * len(CSV_FIELDS))
        return buf.getvalue()

    def import_csv(self, content: str, actor: str) -> tuple[int, list[str]]:
        from src.config import DISPLAY_TZ as TZ
        ok, errors = 0, []
        for i, row in enumerate(csv.DictReader(io.StringIO(content)), start=2):
            if not any((v or "").strip() for v in row.values()):
                continue
            try:
                when = None
                if (row.get("measured_at_local") or "").strip():
                    when = datetime.fromisoformat(row["measured_at_local"].strip())
                    when = when.replace(tzinfo=TZ) if when.tzinfo is None else when
                self.add(MeasurementIn(
                    case_id=row["case_id"], case_type=row.get("case_type", ""), method="manual",
                    metric=row["metric"].strip(), value=float(row["value"]), person=row.get("person", ""),
                    source_evidence=row.get("source_evidence", ""), measured_at=when, notes=row.get("notes", ""),
                    is_real_data=(row.get("is_real_data", "").strip().lower() in {"1", "true", "si", "sí", "yes"}),
                ), actor)
                ok += 1
            except Exception as e:  # noqa: BLE001
                errors.append(f"Fila {i}: {e}")
        return ok, errors
