"""Fixtures de prueba. Datos sintéticos, no confidenciales. Cada prueba usa su propia base temporal."""
from __future__ import annotations

import sys
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import Settings  # noqa: E402
from src.container import build_container  # noqa: E402
from src.schemas import TaskCreate  # noqa: E402


class FakeHttpError(Exception):
    def __init__(self, status: int):
        super().__init__(f"HTTP {status}")
        self.status_code = status


class _Req:
    def __init__(self, fn):
        self.fn = fn

    def execute(self):
        return self.fn()


class FakeEvents:
    """Imita googleapiclient: events().insert/patch/delete/get(...).execute()."""

    def __init__(self, store: "FakeGoogle"):
        self.g = store

    def _maybe_fail(self, op):
        if self.g.fail_next:
            code = self.g.fail_next.pop(0)
            raise FakeHttpError(code)
        self.g.calls.append(op)

    def insert(self, calendarId, body):
        def f():
            self._maybe_fail("insert")
            eid = body.get("id") or f"auto{len(self.g.events)}"
            if eid in self.g.events:
                raise FakeHttpError(409)
            self.g.events[eid] = dict(body, id=eid, status="confirmed")
            return self.g.events[eid]
        return _Req(f)

    def patch(self, calendarId, eventId, body):
        def f():
            self._maybe_fail("patch")
            if eventId not in self.g.events:
                raise FakeHttpError(404)
            self.g.events[eventId].update(body)
            return self.g.events[eventId]
        return _Req(f)

    def delete(self, calendarId, eventId):
        def f():
            self._maybe_fail("delete")
            if eventId not in self.g.events:
                raise FakeHttpError(404)
            del self.g.events[eventId]
            return {}
        return _Req(f)

    def get(self, calendarId, eventId):
        def f():
            self._maybe_fail("get")
            if eventId not in self.g.events:
                raise FakeHttpError(404)
            return self.g.events[eventId]
        return _Req(f)


class FakeGoogle:
    def __init__(self):
        self.events: dict[str, dict] = {}
        self.calls: list[str] = []
        self.fail_next: list[int] = []

    def events_api(self):
        return FakeEvents(self)

    def factory(self):
        g = self

        class Svc:
            def events(self_inner):
                return FakeEvents(g)
        return Svc()


@pytest.fixture(autouse=True)
def _sin_servicios_externos(monkeypatch):
    # src.config carga el .env local; sin esto, una prueba que lee Settings() llamaría al LLM real.
    monkeypatch.setenv("LLM_PROVIDER", "none")
    monkeypatch.setenv("GOOGLE_CALENDAR_ENABLED", "false")
    monkeypatch.setenv("APP_ACCESS_CODE", "")


@pytest.fixture
def settings(tmp_path):
    return replace(Settings(), database_url=f"sqlite:///{tmp_path / 'test.db'}", llm_provider="none",
                   llm_api_key="", team_members=("Ana", "Luis", "Marta"), stale_days=3, due_soon_hours=48)


@pytest.fixture
def fake_google():
    return FakeGoogle()


@pytest.fixture
def c(settings, fake_google, monkeypatch, tmp_path):
    import src.services.calendar_ics as ics
    monkeypatch.setattr(ics, "EXPORT_DIR", tmp_path / "exports")
    return build_container(settings, google_factory=fake_google.factory)


@pytest.fixture
def now():
    return datetime.now(timezone.utc)


@pytest.fixture
def make_task(c, now):
    def _mk(title="Preparar informe semanal", owner="Ana", due_in_hours: float | None = 72, **kw):
        due = now + timedelta(hours=due_in_hours) if due_in_hours is not None else None
        return c.tasks.create_task(TaskCreate(title=title, owner=owner, due_at_utc=due, **kw), actor="ana.test")
    return _mk


SAMPLES = Path(__file__).resolve().parent.parent / "data_samples" / "solicitudes"


def sample(sid: str) -> str:
    return (SAMPLES / f"{sid}.txt").read_text(encoding="utf-8")


@pytest.fixture
def make_request(c):
    from src.services.request_service import RequestCreate

    def _mk(sid="SOL-01", text=None, **kw):
        return c.requests.create(RequestCreate(raw_text=text or sample(sid), case_id=kw.pop("case_id", sid), **kw),
                                 actor="ana.test")
    return _mk
