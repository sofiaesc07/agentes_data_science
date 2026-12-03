"""Bitácora persistente de ejecuciones de agentes/servicios, con redacción de datos sensibles.

La bitácora se escribe en su propia transacción: una denegación o un error quedan
registrados aunque la operación principal haga rollback.
"""
from __future__ import annotations

import json
import re
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterator

from sqlalchemy import select

from src.db import Database
from src.models import AgentRun, utcnow

MAX_LEN = 500

_REDACTIONS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._\-]+"), r"\1 [REDACTADO]"),
    (re.compile(r"(?i)\b(password|contraseña|passwd|pwd|token|api[_-]?key|secret|client_secret|access_token|refresh_token)\b\s*[:=]\s*\S+"), r"\1=[REDACTADO]"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{10,}\b"), "[CLAVE_REDACTADA]"),
    (re.compile(r"\bya29\.[A-Za-z0-9_\-]+"), "[TOKEN_REDACTADO]"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}"), "[CLAVE_REDACTADA]"),
    (re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"), "[EMAIL]"),
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[NUMERO_REDACTADO]"),  # tarjetas, DPI (13 dígitos)
    (re.compile(r"\+?\b\d{3}[ -]?\d{4}[ -]?\d{4}\b|\b\d{4}[ -]\d{4}\b"), "[TELEFONO]"),
]


def redact(value: Any, max_len: int = MAX_LEN) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        try:
            value = json.dumps(value, ensure_ascii=False, default=str)
        except TypeError:
            value = str(value)
    for pat, repl in _REDACTIONS:
        value = pat.sub(repl, value)
    if len(value) > max_len:
        value = value[: max_len - 3] + "..."
    return value


def new_correlation_id() -> str:
    return str(uuid.uuid4())


@dataclass
class RunRecorder:
    agent_name: str
    action: str
    correlation_id: str
    input_summary: str
    tools: list[str] = field(default_factory=list)
    outcome: str = "ok"
    output_summary: str = ""
    error_message: str | None = None

    def use_tool(self, name: str) -> None:
        if name not in self.tools:
            self.tools.append(name)

    def set(self, outcome: str, output: Any = "") -> None:
        self.outcome = outcome
        self.output_summary = redact(output)


class AuditRepository:
    def __init__(self, db: Database):
        self.db = db

    @contextmanager
    def run(self, agent_name: str, action: str, input_data: Any = None,
            correlation_id: str | None = None, tools: list[str] | None = None) -> Iterator[RunRecorder]:
        rec = RunRecorder(
            agent_name=agent_name, action=action,
            correlation_id=correlation_id or new_correlation_id(),
            input_summary=redact(input_data), tools=list(tools or []),
        )
        started = utcnow()
        t0 = time.perf_counter()
        try:
            yield rec
        except Exception as exc:
            rec.outcome = "error" if rec.outcome == "ok" else rec.outcome
            rec.error_message = redact(f"{type(exc).__name__}: {exc}")
            raise
        finally:
            self._persist(rec, started, (time.perf_counter() - t0) * 1000)

    def record(self, agent_name: str, action: str, outcome: str, input_data: Any = None,
               output: Any = None, tools: list[str] | None = None,
               correlation_id: str | None = None, error: str | None = None) -> str:
        rec = RunRecorder(agent_name, action, correlation_id or new_correlation_id(),
                          redact(input_data), list(tools or []), outcome, redact(output),
                          redact(error) if error else None)
        now = utcnow()
        self._persist(rec, now, 0.0)
        return rec.correlation_id

    def _persist(self, rec: RunRecorder, started: datetime, duration_ms: float) -> None:
        with self.db.session() as s:
            s.add(AgentRun(
                correlation_id=rec.correlation_id, agent_name=rec.agent_name, action=rec.action,
                input_summary=rec.input_summary, output_summary=rec.output_summary,
                tools_json=json.dumps(rec.tools, ensure_ascii=False), started_at=started,
                finished_at=utcnow(), duration_ms=round(duration_ms, 2), outcome=rec.outcome,
                error_message=rec.error_message,
            ))

    def list_runs(self, limit: int = 500, agent: str | None = None, outcome: str | None = None,
                  correlation_id: str | None = None) -> list[AgentRun]:
        with self.db.session() as s:
            q = select(AgentRun).order_by(AgentRun.started_at.desc()).limit(limit)
            if agent:
                q = q.where(AgentRun.agent_name == agent)
            if outcome:
                q = q.where(AgentRun.outcome == outcome)
            if correlation_id:
                q = q.where(AgentRun.correlation_id == correlation_id)
            return list(s.scalars(q))
