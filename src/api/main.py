"""API REST (FastAPI) sobre los servicios existentes. No duplica lógica: delega en
RequestService, TaskService, Orchestrator, ApprovalService, ImpactService, ReportsService.

Ejecutar:  py -m uvicorn src.api.main:app --reload --port 8000
Identidad: cabecera X-User (sin autenticación; ver docs/LIMITATIONS.md).
"""
from __future__ import annotations

import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request as FRequest
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select

from src.agents import governance
from src.agents.llm_adapter import LLMError
from src.agents.agent_3 import spec_to_markdown
from src.api import serializers as S
from src.config import BASE_DIR
from src.container import Container, build_container
from src.domain.template import load_template
from src.models import CalendarEvent, Request, Task, utcnow
from src.repositories.tasks import ConcurrencyError, NotFoundError, TaskRepository
from src.schemas import StatusChange, TaskCreate, TaskEdit
from src.services import own_calendar
from src.services.approval_service import ProposalNotPendingError
from src.services.impact_service import ImpactService, MeasurementIn
from src.services.reports_service import ReportsService
from src.services.request_service import RequestCreate
from src.services.task_service import InvalidTransitionError, UnauthorizedActorError

SAMPLES = BASE_DIR / "data_samples" / "solicitudes"
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"


# ----------------------------------------------------------------------------- cuerpos
class RequestIn(BaseModel):
    raw_text: str
    case_id: str | None = None
    channel: str = "correo"
    received_at_utc: datetime | None = None
    is_evaluation: bool = False


class RequestPatch(BaseModel):
    title: str | None = None
    requester: str | None = None
    cancel: bool = False


class ConfirmIn(BaseModel):
    field: str
    value: str | list[str]


class ApproveSpecIn(BaseModel):
    version: int
    accept_pending: bool = False


class RoundIn(BaseModel):
    task_ids: list[str]


class AnswerIn(BaseModel):
    answer: str


class AudioIn(BaseModel):
    format: Literal["wav", "mp3", "m4a", "ogg", "webm", "flac", "aac"]
    # Base64 de hasta unos 25 MB de audio.
    data: str = Field(min_length=100, max_length=35_000_000)


class ReplyIn(BaseModel):
    text: str = Field(min_length=2, max_length=8000)


class TaskIn(BaseModel):
    title: str
    description: str = ""
    owner: str | None = None
    priority: str = "media"
    due_at_utc: datetime | None = None
    request_id: str | None = None


class TaskPatch(BaseModel):
    revision: int
    title: str | None = None
    description: str | None = None
    owner: str | None = None
    priority: str | None = None
    due_at_utc: datetime | None = None
    clear_owner: bool = False
    clear_due: bool = False


class StatusIn(BaseModel):
    new_status: str
    revision: int
    reason: str = ""


class CommentIn(BaseModel):
    body: str


class DecisionIn(BaseModel):
    overrides: dict[str, Any] | None = None
    note: str = ""


class AskIn(BaseModel):
    agent: str
    text: str = Field(max_length=20000)


class CodeIn(BaseModel):
    code: str


class MeasurementBody(BaseModel):
    case_id: str
    metric: str
    value: float
    person: str = ""
    source_evidence: str = ""
    notes: str = ""
    is_real_data: bool = False


# ----------------------------------------------------------------------------- app
def create_app(container: Container | None = None) -> FastAPI:
    app = FastAPI(title="Clarifica — API", version="1.0.0")
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                       allow_methods=["*"], allow_headers=["*"])

    @lru_cache(maxsize=1)
    def _c() -> Container:
        return container or build_container()

    def c() -> Container:
        return _c()

    def user(x_user: str | None = Header(default=None)) -> str:
        from urllib.parse import unquote
        name = unquote(x_user or "").strip()
        if not name:
            raise HTTPException(400, "Indique el usuario (perfil arriba a la derecha).")
        return name[:120]

    # ---------- código de acceso (opcional, para publicar la app): APP_ACCESS_CODE
    PUBLIC_API = {"/api/health", "/api/auth/status", "/api/auth/check"}

    @app.middleware("http")
    async def access_gate(request: FRequest, call_next):
        code = _c().settings.app_access_code
        path = request.url.path
        if code and path.startswith("/api") and path not in PUBLIC_API:
            import hmac
            given = request.headers.get("x-access-code") or request.query_params.get("access") or ""
            if not hmac.compare_digest(given.encode(), code.encode()):
                return JSONResponse({"detail": "Código de acceso requerido."}, status_code=401)
        return await call_next(request)

    @app.get("/api/auth/status")
    def auth_status():
        return {"required": bool(_c().settings.app_access_code), "app": "Clarifica"}

    @app.post("/api/auth/check")
    def auth_check(body: CodeIn):
        import hmac
        code = _c().settings.app_access_code
        if code and not hmac.compare_digest(body.code.encode(), code.encode()):
            raise HTTPException(401, "Código incorrecto.")
        return {"ok": True}

    # ---------- errores de dominio → HTTP
    def _err(status: int, msg: str):
        return JSONResponse({"detail": msg}, status_code=status)

    app.add_exception_handler(NotFoundError, lambda r, e: _err(404, str(e)))
    app.add_exception_handler(ConcurrencyError, lambda r, e: _err(409, str(e)))
    app.add_exception_handler(InvalidTransitionError, lambda r, e: _err(409, str(e)))
    app.add_exception_handler(ProposalNotPendingError, lambda r, e: _err(409, str(e)))
    app.add_exception_handler(UnauthorizedActorError, lambda r, e: _err(403, str(e)))
    app.add_exception_handler(ValidationError, lambda r, e: _err(422, "; ".join(
        f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())))
    app.add_exception_handler(ValueError, lambda r, e: _err(422, str(e)))

    def autosync(ct: Container, u: str) -> dict | None:
        """Tras una acción humana que cambia el calendario propio, lo proyecta en Google (si está conectado).
        Nunca rompe la operación principal: los errores quedan por evento y en la bitácora."""
        st = ct.settings
        if not (st.google_enabled and st.google_autosync and ct.google.is_connected()):
            return None
        try:
            return ct.google.sync_own_events(u)
        except Exception as exc:  # noqa: BLE001
            return {"errors": -1, "messages": [f"{type(exc).__name__}"]}

    # ---------- configuración / salud
    @app.get("/api/health")
    def health(ct: Container = Depends(c)):
        return {"ok": True, "db": ct.db.url.rsplit("/", 1)[-1]}

    @app.get("/api/config")
    def config(ct: Container = Depends(c)):
        st = ct.settings
        return {"mode": st.mode_label, "llm_enabled": st.llm_enabled,
                "google": {"enabled": st.google_enabled, "mode": st.google_auth_mode,
                           "connected": ct.google.is_connected() if st.google_enabled else False},
                "template": {"name": load_template().nombre, "fields": [
                    {"key": f.clave, "label": f.etiqueta, "required": f.obligatorio, "type": f.tipo}
                    for f in load_template().campos]},
                "db": ct.db.url.rsplit("/", 1)[-1]}

    # ---------- dashboard / reportes
    @app.get("/api/dashboard")
    def dashboard(ct: Container = Depends(c)):
        rs = ReportsService(ct.db)
        return {**rs.dashboard(), "activity": rs.activity(15)}

    @app.get("/api/reports")
    def reports(ct: Container = Depends(c)):
        rep = ct.impact.compute()
        return {**ReportsService(ct.db).reports(), "impact": {
            "status": rep.status, "n_cases": rep.n_cases, "message": rep.message,
            "calendar_conflicts": rep.calendar_conflicts, "rows": rep.system_rows, "excluded": rep.excluded,
            "summaries": [s.__dict__ for s in rep.summaries]}}

    @app.get("/api/notifications")
    def notifications(ct: Container = Depends(c)):
        now = utcnow()
        with ct.db.session() as s:
            props = TaskRepository(s).proposals("pending")
            overdue = [t for t in TaskRepository(s).list(include_terminal=False) if t.due_at_utc and t.due_at_utc < now]
        items = [{"type": "propuesta", "id": p.id, "title": f"Propuesta de {p.agent}: {p.action_type}",
                  "at": S.iso(p.requested_at)} for p in props]
        items += [{"type": "vencido", "id": t.id, "title": f"Vencido: {t.title}", "at": S.iso(t.due_at_utc)}
                  for t in overdue]
        return {"count": len(items), "items": items[:30]}

    @app.get("/api/search")
    def search(q: str = Query(min_length=2), ct: Container = Depends(c)):
        ql = q.lower()
        reqs = [r for r in ct.requests.list() if ql in (r.title or "").lower() or ql in (r.case_id or "").lower()
                or ql in (r.requester or "").lower()]
        tasks = [t for t in ct.tasks.list_tasks() if ql in t.title.lower() or ql in (t.owner or "").lower()]
        return {"projects": [{"id": r.id, "title": r.title or r.case_id, "case_id": r.case_id} for r in reqs[:8]],
                "tasks": [{"id": t.id, "title": t.title, "status": t.status} for t in tasks[:8]]}

    # ---------- proyectos (solicitudes)
    def _counts(ct: Container, rid: str) -> dict:
        ts = ct.requests.pendientes(rid)
        return {"tasks_total": len(ts), "tasks_open": sum(t.status not in ("completada", "cancelada") for t in ts),
                "tasks_overdue": sum(S.task(t)["overdue"] for t in ts), "rounds_count": len(ct.requests.rounds(rid))}

    @app.get("/api/projects")
    def list_projects(ct: Container = Depends(c)):
        return [S.request(r, ct.requests.latest_spec(r.id), _counts(ct, r.id)) for r in ct.requests.list()]

    @app.post("/api/projects", status_code=201)
    def create_project(body: RequestIn, u: str = Depends(user), ct: Container = Depends(c)):
        r = ct.requests.create(RequestCreate(**body.model_dump()), u)
        return S.request(r)

    @app.get("/api/projects/{rid}")
    def get_project(rid: str, ct: Container = Depends(c)):
        r = ct.requests.get(rid)
        specs = ct.requests.specs(rid)
        with ct.db.session() as s:
            props = [S.proposal(p) for p in TaskRepository(s).proposals("pending")
                     if json.loads(p.payload_json).get("request_id") == rid
                     or (p.task_id and s.get(Task, p.task_id) and s.get(Task, p.task_id).request_id == rid)]
            events = [S.event(e) for e in s.scalars(select(CalendarEvent).where(CalendarEvent.request_id == rid)
                                                   .order_by(CalendarEvent.start_utc))]
        return {**S.request(r, specs[-1] if specs else None, _counts(ct, rid)), "raw_text": r.raw_text,
                "confirmed": ct.requests.confirmed(rid), "specs": [S.spec(sv) for sv in specs],
                "tasks": [S.task(t) for t in ct.requests.pendientes(rid)],
                "rounds": [S.round_(rd) for rd in ct.requests.rounds(rid)], "proposals": props, "events": events}

    @app.patch("/api/projects/{rid}")
    def patch_project(rid: str, body: RequestPatch, u: str = Depends(user), ct: Container = Depends(c)):
        return S.request(ct.requests.update_meta(rid, u, body.title, body.requester, body.cancel))

    @app.post("/api/projects/{rid}/process")
    def process_project(rid: str, u: str = Depends(user), ct: Container = Depends(c)):
        res = ct.orchestrator.process_request(rid, u)
        return res.model_dump()

    @app.post("/api/projects/{rid}/confirm")
    def confirm_field(rid: str, body: ConfirmIn, u: str = Depends(user), ct: Container = Depends(c)):
        ct.requests.confirm_field(rid, body.field, body.value, u)
        return {"ok": True}

    @app.post("/api/projects/{rid}/approve")
    def approve_spec(rid: str, body: ApproveSpecIn, u: str = Depends(user), ct: Container = Depends(c)):
        r = ct.requests.approve_spec(rid, body.version, u, body.accept_pending)
        autosync(ct, u)
        return S.request(r)

    @app.post("/api/transcribe")
    def transcribe(body: AudioIn, u: str = Depends(user), ct: Container = Depends(c)):
        entrada = {"formato": body.format, "actor": u}
        try:
            out = ct.orchestrator.llm.transcribe(body.data, body.format)
        except LLMError as e:
            ct.audit.record("servicio_transcripcion", "transcribir_audio", "error", entrada, str(e),
                            ["openrouter.audio"], error=str(e))
            raise HTTPException(503, f"No se pudo transcribir ({e}). Pegue el texto a mano.") from e
        ct.audit.record("servicio_transcripcion", "transcribir_audio", "ok", entrada,
                        {"segundos": out["seconds"], "costo": out["cost"], "texto": out["text"][:300]},
                        ["openrouter.audio"])
        return out

    @app.post("/api/projects/{rid}/reply")
    def read_reply(rid: str, body: ReplyIn, u: str = Depends(user), ct: Container = Depends(c)):
        ct.requests.get(rid)
        return ct.orchestrator.read_reply(rid, body.text, u).model_dump()

    @app.post("/api/projects/{rid}/rounds")
    def record_round(rid: str, body: RoundIn, u: str = Depends(user), ct: Container = Depends(c)):
        return S.round_(ct.requests.record_round(rid, body.task_ids, u))

    @app.get("/api/projects/{rid}/spec.md", response_class=PlainTextResponse)
    def spec_md(rid: str, ct: Container = Depends(c)):
        sv = ct.requests.latest_spec(rid)
        if not sv:
            raise HTTPException(404, "La solicitud aún no tiene ficha")
        return PlainTextResponse(spec_to_markdown(json.loads(sv.spec_json), ct.requests.get(rid).title),
                                 headers={"Content-Disposition": f'attachment; filename="ficha_{rid[:8]}.md"'})

    @app.get("/api/samples")
    def samples():
        return [{"id": p.stem, "preview": p.read_text(encoding="utf-8").splitlines()[0:4]}
                for p in sorted(SAMPLES.glob("*.txt"))]

    @app.get("/api/samples/{sid}")
    def sample(sid: str):
        p = SAMPLES / f"{Path(sid).name}.txt"
        if not p.exists():
            raise HTTPException(404, "Ejemplo no existe")
        return {"id": p.stem, "text": p.read_text(encoding="utf-8")}

    # ---------- tareas (pendientes)
    @app.get("/api/tasks")
    def list_tasks(project: str | None = None, status: str | None = None, ct: Container = Depends(c)):
        ts = ct.tasks.list_tasks(status=status.split(",") if status else None)
        if project:
            ts = [t for t in ts if t.request_id == project]
        reqs = {r.id: r for r in ct.requests.list()}
        return [{**S.task(t), "project": (reqs[t.request_id].case_id or reqs[t.request_id].title)
                 if t.request_id in reqs else None} for t in ts]

    @app.post("/api/tasks", status_code=201)
    def create_task(body: TaskIn, u: str = Depends(user), ct: Container = Depends(c)):
        t = ct.tasks.create_task(TaskCreate(**body.model_dump(), kind="accion"), u)
        return S.task(t)

    @app.get("/api/tasks/{tid}")
    def get_task(tid: str, ct: Container = Depends(c)):
        d = ct.tasks.detail(tid)
        with ct.db.session() as s:
            evs = list(s.scalars(select(CalendarEvent).where(CalendarEvent.task_id == tid)))
            props = [S.proposal(p) for p in TaskRepository(s).proposals() if p.task_id == tid]
            link = TaskRepository(s).calendar_link(tid, "google")
        return {**S.task(d.task),
                "history": [{"from": h.old_status, "to": h.new_status, "by": h.changed_by,
                             "at": S.iso(h.changed_at_utc), "source": h.source, "reason": h.reason,
                             "correlation_id": h.correlation_id} for h in d.history],
                "comments": [{"id": cm.id, "author": cm.author, "body": cm.body, "at": S.iso(cm.created_at_utc)}
                             for cm in d.comments],
                "events": [S.event(e) for e in evs], "proposals": props,
                "google": {"sync_status": link.sync_status, "last_error": link.last_error,
                           "event_id": link.event_id} if link else None}

    @app.patch("/api/tasks/{tid}")
    def patch_task(tid: str, body: TaskPatch, u: str = Depends(user), ct: Container = Depends(c)):
        data = body.model_dump(exclude={"revision"}, exclude_none=True)
        return S.task(ct.tasks.edit_task(tid, body.revision, TaskEdit(**data), u))

    @app.post("/api/tasks/{tid}/status")
    def change_status(tid: str, body: StatusIn, u: str = Depends(user), ct: Container = Depends(c)):
        cur = ct.tasks.get_task(tid)
        if body.new_status == "completada" and cur.kind == "pregunta":
            raise HTTPException(409, "Una pregunta se completa registrando la respuesta del solicitante (botón Responder).")
        if body.new_status == "completada" and cur.kind == "revision_ficha":
            raise HTTPException(409, "La revisión se completa aprobando la ficha del proyecto.")
        t = ct.tasks.change_status(tid, body.revision, StatusChange(new_status=body.new_status, reason=body.reason), u)
        if t.status in ("completada", "cancelada"):
            with ct.db.session() as s:
                own_calendar.resolve_task_events(s, tid, "resuelto" if t.status == "completada" else "cancelado")
            autosync(ct, u)
        return S.task(t)

    @app.post("/api/tasks/{tid}/comments", status_code=201)
    def comment(tid: str, body: CommentIn, u: str = Depends(user), ct: Container = Depends(c)):
        cm = ct.tasks.add_comment(tid, u, body.body)
        return {"id": cm.id}

    @app.post("/api/tasks/{tid}/answer")
    def answer(tid: str, body: AnswerIn, u: str = Depends(user), ct: Container = Depends(c)):
        t = ct.requests.answer_question(tid, body.answer, u)
        autosync(ct, u)
        return S.task(t)

    # ---------- propuestas / revisión humana
    @app.get("/api/proposals")
    def proposals(status: str | None = "pending", ct: Container = Depends(c)):
        with ct.db.session() as s:
            return [S.proposal(p) for p in TaskRepository(s).proposals(status or None)]

    @app.post("/api/proposals/{pid}/approve")
    def approve(pid: str, body: DecisionIn, u: str = Depends(user), ct: Container = Depends(c)):
        out = ct.approvals.approve(pid, u, body.overrides)
        sync = autosync(ct, u)
        return {"ok": out.ok, "message": out.message, "task_id": out.task_id, "google": sync}

    @app.post("/api/proposals/{pid}/reject")
    def reject(pid: str, body: DecisionIn, u: str = Depends(user), ct: Container = Depends(c)):
        ct.approvals.reject(pid, u, body.note)
        return {"ok": True}

    # ---------- agentes
    @app.get("/api/agents")
    def agents(ct: Container = Depends(c)):
        runs = ct.audit.list_runs(limit=2000)
        out = []
        for name, pol in governance.POLICIES.items():
            a = ct.orchestrator.agents[name]
            mine = [r for r in runs if r.agent_name == name]
            out.append({"name": name, "display_name": a.display_name, "system_prompt": a.system_prompt,
                        "actions": sorted(pol.allowed_actions), "tools": sorted(pol.allowed_tools),
                        "proposals": sorted(pol.allowed_proposals),
                        "runs": len(mine), "denied": sum(r.outcome == "denegado" for r in mine),
                        "errors": sum(r.outcome == "error" for r in mine),
                        "last_run": S.iso(mine[0].started_at) if mine else None})
        return {"agents": out, "forbidden": sorted(governance.FORBIDDEN_FOR_AGENTS),
                "mode": ct.settings.mode_label}

    @app.post("/api/agents/ask")
    def ask(body: AskIn, u: str = Depends(user), ct: Container = Depends(c)):
        return ct.orchestrator.ask(body.agent, body.text, u).model_dump()

    @app.post("/api/agents/tracking")
    def tracking(u: str = Depends(user), ct: Container = Depends(c)):
        return ct.orchestrator.tracking(u).model_dump()

    # ---------- calendario
    @app.get("/api/calendar")
    def calendar(ct: Container = Depends(c)):
        with ct.db.session() as s:
            evs = own_calendar.scheduled_events(s, include_all=True)
            conflicts = own_calendar.find_conflicts(evs)
            tasks = {t.id: t for t in TaskRepository(s).list()}
            links = TaskRepository(s).calendar_links()
        deadlines = [{"task_id": t.id, "title": t.title, "due_at_utc": S.iso(t.due_at_utc), "status": t.status,
                      "overdue": S.task(t)["overdue"]} for t in tasks.values() if t.due_at_utc]
        return {"events": [{**S.event(e), "task_status": tasks[e.task_id].status if e.task_id in tasks else None}
                           for e in evs],
                "deadlines": deadlines, "conflicts": len(conflicts),
                "google": {"enabled": ct.settings.google_enabled, "mode": ct.settings.google_auth_mode,
                           "connected": ct.google.is_connected() if ct.settings.google_enabled else False,
                           "synced": sum(e.google_sync_status == "sincronizado" for e in evs),
                           "errors": sum(e.google_sync_status in ("error", "sin_permiso", "requiere_reconexion",
                                                                  "limite_tasa", "eliminado_externamente") for e in evs),
                           "pending": sum(e.status == "programado" and e.google_sync_status != "sincronizado" for e in evs),
                           "links": [{"task_id": l.task_id, "sync_status": l.sync_status, "last_error": l.last_error,
                                      "last_sync_at": S.iso(l.last_sync_at)} for l in links if l.provider == "google"]}}

    @app.get("/api/calendar.ics")
    def calendar_ics(ct: Container = Depends(c)):
        with ct.db.session() as s:
            data = own_calendar.build_calendar_ics(own_calendar.scheduled_events(s, include_all=True))
        return Response(data, media_type="text/calendar",
                        headers={"Content-Disposition": 'attachment; filename="calendario_seguimiento.ics"'})

    @app.post("/api/calendar/google/sync")
    def google_sync_all(u: str = Depends(user), ct: Container = Depends(c)):
        if not ct.settings.google_enabled:
            raise HTTPException(409, "Google Calendar no está configurado (GOOGLE_CALENDAR_ENABLED=false).")
        if not ct.google.is_connected():
            raise HTTPException(409, "Google Calendar no está conectado: falta la cuenta de servicio o el token OAuth.")
        return ct.google.sync_own_events(u)

    @app.post("/api/calendar/google/sync/{tid}")
    def google_sync(tid: str, u: str = Depends(user), ct: Container = Depends(c)):
        if not ct.settings.google_enabled:
            raise HTTPException(409, "Google Calendar no está configurado (GOOGLE_CALENDAR_ENABLED=false).")
        if not ct.google.is_connected():
            raise HTTPException(409, "Google Calendar no está conectado: ejecute la conexión OAuth (docs/GOOGLE_CALENDAR.md).")
        r = ct.google.sync_task(tid, u)
        return {"ok": r.ok, "sync_status": r.sync_status, "message": r.message, "event_id": r.event_id}

    # ---------- bitácora
    @app.get("/api/audit")
    def audit(agent: str | None = None, outcome: str | None = None, correlation_id: str | None = None,
              q: str | None = None, limit: int = 500, ct: Container = Depends(c)):
        runs = ct.audit.list_runs(limit=min(limit, 5000), agent=agent or None, outcome=outcome or None,
                                  correlation_id=correlation_id or None)
        if q:
            ql = q.lower()
            runs = [r for r in runs if ql in (r.input_summary + r.output_summary + r.action + r.agent_name).lower()]
        return [S.run(r) for r in runs]

    @app.get("/api/audit.csv")
    def audit_csv(ct: Container = Depends(c)):
        from src.ui.audit import runs_df
        return Response(runs_df(ct.audit.list_runs(limit=5000)).to_csv(index=False).encode("utf-8-sig"),
                        media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="bitacora.csv"'})

    # ---------- impacto
    @app.post("/api/impact/measurements", status_code=201)
    def add_measurement(body: MeasurementBody, u: str = Depends(user), ct: Container = Depends(c)):
        m = ct.impact.add(MeasurementIn(**body.model_dump(), method="manual"), u)
        return {"id": m.id}

    @app.get("/api/impact/measurements")
    def list_measurements(ct: Container = Depends(c)):
        return [{"id": m.id, "case_id": m.case_id, "metric": m.metric, "value": m.value, "real": m.is_real_data,
                 "evidence": m.source_evidence, "excluded": m.excluded, "measured_at": S.iso(m.measured_at)}
                for m in ct.impact.list()]

    @app.get("/api/impact/template.csv")
    def template_csv():
        return Response(ImpactService.template_csv(), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="measurements_template.csv"'})

    # ---------- frontend compilado (producción): un solo proceso sirve API + interfaz
    if FRONTEND_DIST.exists():
        app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa(full_path: str):
            f = FRONTEND_DIST / full_path
            if full_path and f.is_file() and FRONTEND_DIST in f.resolve().parents:
                return FileResponse(f)
            return FileResponse(FRONTEND_DIST / "index.html")

    return app


app = create_app()
