"""Adaptador OPCIONAL de Google Calendar (OAuth de usuario, app de escritorio).

- Credenciales OAuth del cliente y token del usuario se guardan FUERA del repositorio.
- Solo se llama después de una aprobación humana (desde ApprovalService o la pantalla Calendario).
- Idempotencia: ID de evento determinista por tarea + event_id persistido en calendar_links.
  Primera publicación → events.insert; siguientes → events.patch; 409 en insert → patch.
- Nunca se marca «sincronizado» sin una respuesta de la API que contenga el id del evento.
- Un evento borrado externamente (404 en patch) NO se recrea solo: queda
  «eliminado_externamente» y requiere reconciliación humana.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from src.config import Settings
from src.db import Database
from src.models import utcnow
from src.repositories.audit import AuditRepository, redact
from src.repositories.tasks import TaskRepository
from src.services.calendar_ics import EVENT_DURATION

SCOPES = [os.getenv("GOOGLE_SCOPE", "https://www.googleapis.com/auth/calendar.events")]


@dataclass
class SyncResult:
    ok: bool
    sync_status: str
    message: str
    event_id: str | None = None


def http_status(exc: Exception) -> int | None:
    for attr in ("status_code",):
        v = getattr(exc, attr, None)
        if isinstance(v, int):
            return v
    resp = getattr(exc, "resp", None)
    st = getattr(resp, "status", None)
    try:
        return int(st) if st is not None else None
    except (TypeError, ValueError):
        return None


def deterministic_event_id(task_id: str, generation: int = 0) -> str:
    # base32hex: solo a-v y 0-9. "tk" + hex del UUID (0-9a-f) es válido.
    base = "tk" + task_id.replace("-", "").lower()
    return base if generation == 0 else f"{base}r{generation}"


class GoogleCalendarService:
    def __init__(self, db: Database, audit: AuditRepository, settings: Settings,
                 service_factory: Callable[[], Any] | None = None):
        self.db = db
        self.audit = audit
        self.settings = settings
        self._factory = service_factory

    # --- conexión OAuth ---
    @property
    def token_path(self) -> Path:
        return Path(self.settings.google_token_file)

    @property
    def service_account_configured(self) -> bool:
        st = self.settings
        return bool(st.google_service_account_json.strip()) or (
            bool(st.google_service_account_file) and Path(st.google_service_account_file).exists())

    def is_connected(self) -> bool:
        if self._factory is not None:
            return True
        if self.settings.google_auth_mode == "service_account":
            return self.service_account_configured
        return self.token_path.exists()

    def connect(self) -> str:
        """Abre el navegador local para el consentimiento OAuth (InstalledAppFlow)."""
        try:
            from google_auth_oauthlib.flow import InstalledAppFlow  # type: ignore
        except ImportError as exc:
            raise RuntimeError("Instale requirements.txt para usar Google Calendar") from exc
        cred_file = Path(self.settings.google_credentials_file)
        if not cred_file.exists():
            raise FileNotFoundError(f"No existe {cred_file}. Descargue el cliente OAuth (Desktop app) — ver docs/GOOGLE_CALENDAR.md")
        flow = InstalledAppFlow.from_client_secrets_file(str(cred_file), SCOPES)
        creds = flow.run_local_server(port=0)
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        self.token_path.write_text(creds.to_json(), encoding="utf-8")
        try:
            os.chmod(self.token_path, 0o600)
        except OSError:
            pass
        self.audit.record("google_calendar", "conectar", "ok", {"scopes": SCOPES}, "token guardado fuera del repo",
                          ["oauth.installed_app_flow"])
        return "Conectado"

    def disconnect(self) -> None:
        if self.token_path.exists():
            self.token_path.unlink()
        self.audit.record("google_calendar", "desconectar", "ok", None, "token local eliminado", ["filesystem"])

    def _service(self):
        if self._factory:
            return self._factory()
        if self.settings.google_auth_mode == "service_account":
            from google.oauth2 import service_account  # type: ignore
            from googleapiclient.discovery import build  # type: ignore
            st = self.settings
            if st.google_service_account_json.strip():
                import json as _json
                creds = service_account.Credentials.from_service_account_info(
                    _json.loads(st.google_service_account_json), scopes=SCOPES)
            elif st.google_service_account_file:
                creds = service_account.Credentials.from_service_account_file(st.google_service_account_file,
                                                                              scopes=SCOPES)
            else:
                raise PermissionError("Cuenta de servicio no configurada")
            return build("calendar", "v3", credentials=creds, cache_discovery=False)
        from google.auth.transport.requests import Request  # type: ignore
        from google.oauth2.credentials import Credentials  # type: ignore
        from googleapiclient.discovery import build  # type: ignore
        if not self.token_path.exists():
            raise PermissionError("No conectado a Google Calendar")
        creds = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)
        if not creds.valid and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            self.token_path.write_text(creds.to_json(), encoding="utf-8")
        return build("calendar", "v3", credentials=creds, cache_discovery=False)

    # --- operaciones ---
    @staticmethod
    def event_body(task, event_id: str | None = None) -> dict:
        body = {
            "summary": f"[Tarea] {task.title}",
            "description": (f"Responsable: {task.owner or 'SIN RESPONSABLE'}\nPrioridad: {task.priority}\n"
                            f"Estado registrado al publicar: {task.status} (rev. {task.revision})\n\n"
                            "Recordatorio de fecha límite. El estado real vive en la aplicación; editar este "
                            "evento no cambia la tarea."),
            "start": {"dateTime": (task.due_at_utc - EVENT_DURATION).isoformat(), "timeZone": "UTC"},
            "end": {"dateTime": task.due_at_utc.isoformat(), "timeZone": "UTC"},
            "extendedProperties": {"private": {"dsaw_task_id": task.id, "dsaw_revision": str(task.revision)}},
        }
        if event_id:
            body["id"] = event_id
        return body

    def _fail(self, task_id: str, exc: Exception, cid: str | None) -> SyncResult:
        code = http_status(exc)
        status, msg = {
            401: ("requiere_reconexion", "Credenciales inválidas o vencidas (401). Reconecte Google Calendar."),
            403: ("error", "Permiso denegado o cuota excedida (403). Revise permisos del calendario."),
            404: ("eliminado_externamente", "El evento ya no existe en Google (404). Requiere reconciliación humana."),
            429: ("limite_tasa", "Límite de solicitudes (429). Reintente más tarde; la operación es idempotente."),
        }.get(code, ("error", f"Error de Google Calendar ({code or type(exc).__name__})."))
        with self.db.session() as s:
            TaskRepository(s).upsert_calendar_link(task_id, "google", sync_status=status,
                                                   last_error=redact(f"{msg} {exc}", 300),
                                                   calendar_id=self.settings.google_calendar_id)
        self.audit.record("google_calendar", "sincronizar", "error", {"task_id": task_id, "http": code}, msg,
                          ["google.calendar.events"], cid, error=str(exc))
        return SyncResult(False, status, msg)

    def sync_task(self, task_id: str, actor: str, correlation_id: str | None = None) -> SyncResult:
        with self.db.session() as s:
            repo = TaskRepository(s)
            task = repo.get(task_id)
            link = repo.calendar_link(task_id, "google")
        if task.due_at_utc is None:
            return SyncResult(False, "info_incompleta", "La tarea no tiene fecha límite; no se publica ningún evento.")
        if link and link.sync_status == "eliminado_externamente":
            return SyncResult(False, "eliminado_externamente",
                              "El evento fue borrado en Google. Use «Recrear evento» si realmente desea volver a publicarlo.")
        cal_id = self.settings.google_calendar_id
        try:
            svc = self._service()
            if link and link.event_id:
                resp = svc.events().patch(calendarId=cal_id, eventId=link.event_id,
                                          body=self.event_body(task)).execute()
                op = "patch"
            else:
                eid = deterministic_event_id(task.id)
                try:
                    resp = svc.events().insert(calendarId=cal_id, body=self.event_body(task, eid)).execute()
                    op = "insert"
                except Exception as exc:  # noqa: BLE001
                    if http_status(exc) != 409:
                        raise
                    resp = svc.events().patch(calendarId=cal_id, eventId=eid, body=self.event_body(task)).execute()
                    op = "patch_tras_409"
        except Exception as exc:  # noqa: BLE001
            return self._fail(task_id, exc, correlation_id)
        event_id = (resp or {}).get("id")
        if not event_id:
            return self._fail(task_id, RuntimeError("Respuesta de la API sin id de evento"), correlation_id)
        with self.db.session() as s:
            TaskRepository(s).upsert_calendar_link(
                task_id, "google", calendar_id=cal_id, event_id=event_id, sync_status="sincronizado",
                last_sync_at=utcnow(), last_error=None, last_synced_revision=task.revision)
        self.audit.record("google_calendar", "sincronizar", "ok", {"task_id": task_id, "op": op, "actor": actor},
                          {"event_id": event_id, "revision": task.revision}, [f"google.calendar.events.{op}"],
                          correlation_id)
        return SyncResult(True, "sincronizado", f"Evento {op} confirmado por la API.", event_id)

    def cancel_event(self, task_id: str, actor: str, confirmed: bool, correlation_id: str | None = None) -> SyncResult:
        if not confirmed:
            raise PermissionError("Eliminar un evento externo requiere confirmación explícita")
        with self.db.session() as s:
            link = TaskRepository(s).calendar_link(task_id, "google")
        if not link or not link.event_id:
            return SyncResult(False, "sin_evento", "No hay evento de Google asociado a esta tarea.")
        try:
            self._service().events().delete(calendarId=link.calendar_id or self.settings.google_calendar_id,
                                            eventId=link.event_id).execute()
        except Exception as exc:  # noqa: BLE001
            if http_status(exc) not in (404, 410):
                return self._fail(task_id, exc, correlation_id)
        with self.db.session() as s:
            TaskRepository(s).upsert_calendar_link(task_id, "google", sync_status="eliminado", last_sync_at=utcnow(),
                                                   last_error=None)
        self.audit.record("google_calendar", "eliminar_evento", "ok", {"task_id": task_id, "actor": actor},
                          {"event_id": link.event_id}, ["google.calendar.events.delete"], correlation_id)
        return SyncResult(True, "eliminado", "Evento eliminado (confirmado por la API o ya no existía).", link.event_id)

    def recreate_event(self, task_id: str, actor: str, correlation_id: str | None = None) -> SyncResult:
        """Reconciliación humana tras un borrado externo: nuevo ID, nunca el mismo."""
        with self.db.session() as s:
            repo = TaskRepository(s)
            task = repo.get(task_id)
            repo.upsert_calendar_link(task_id, "google", event_id=None, sync_status="pendiente")
        try:
            svc = self._service()
            resp = svc.events().insert(calendarId=self.settings.google_calendar_id,
                                       body=self.event_body(task, deterministic_event_id(task.id, task.revision))).execute()
        except Exception as exc:  # noqa: BLE001
            return self._fail(task_id, exc, correlation_id)
        if not (resp or {}).get("id"):
            return self._fail(task_id, RuntimeError("Respuesta sin id"), correlation_id)
        with self.db.session() as s:
            TaskRepository(s).upsert_calendar_link(task_id, "google", event_id=resp["id"], sync_status="sincronizado",
                                                   last_sync_at=utcnow(), last_error=None,
                                                   last_synced_revision=task.revision,
                                                   calendar_id=self.settings.google_calendar_id)
        self.audit.record("google_calendar", "recrear_evento", "ok", {"task_id": task_id, "actor": actor},
                          {"event_id": resp["id"]}, ["google.calendar.events.insert"], correlation_id)
        return SyncResult(True, "sincronizado", "Evento recreado.", resp["id"])

    def check_event_exists(self, task_id: str) -> SyncResult:
        """Lectura opcional para detectar diferencias de agenda. No modifica la tarea."""
        with self.db.session() as s:
            link = TaskRepository(s).calendar_link(task_id, "google")
        if not link or not link.event_id:
            return SyncResult(False, "sin_evento", "Sin evento asociado.")
        try:
            ev = self._service().events().get(calendarId=link.calendar_id or self.settings.google_calendar_id,
                                              eventId=link.event_id).execute()
        except Exception as exc:  # noqa: BLE001
            return self._fail(task_id, exc, None)
        if ev.get("status") == "cancelled":
            return self._fail(task_id, type("E", (Exception,), {"status_code": 404})("evento cancelado en Google"), None)
        return SyncResult(True, link.sync_status, "El evento existe en Google.", link.event_id)


    # ------------------------------------------------------------------ calendario propio → Google
    def sync_own_events(self, actor: str = "sincronizador") -> dict:
        from sqlalchemy import select as _select
        from src.models import CalendarEvent
        out = {"created": 0, "updated": 0, "removed": 0, "unchanged": 0, "errors": 0, "messages": []}
        if not self.is_connected():
            out["messages"].append("Google Calendar no está conectado.")
            out["errors"] = -1
            return out
        cal_id = self.settings.google_calendar_id
        try:
            svc = self._service()
        except Exception as exc:  # noqa: BLE001
            out["errors"] = -1
            out["messages"].append(f"No se pudo autenticar con Google: {type(exc).__name__}: {redact(str(exc), 200)}")
            self.audit.record("google_calendar", "sincronizar_calendario", "error", {"actor": actor}, out["messages"][-1],
                              ["google.auth"], error=str(exc))
            return out
        with self.db.session() as s:
            events = list(s.scalars(_select(CalendarEvent)))
            for e in events:
                try:
                    if e.status == "programado":
                        if not e.google_event_id:
                            gid = own_event_google_id(e.id)
                            try:
                                resp = svc.events().insert(calendarId=cal_id, body=own_event_body(e, True)).execute()
                                op = "created"
                            except Exception as exc:  # noqa: BLE001
                                if http_status(exc) != 409:
                                    raise
                                resp = svc.events().patch(calendarId=cal_id, eventId=gid, body=own_event_body(e)).execute()
                                op = "updated"
                        elif e.google_synced_sequence != e.sequence or e.google_sync_status != "sincronizado":
                            resp = svc.events().patch(calendarId=cal_id, eventId=e.google_event_id,
                                                      body=own_event_body(e)).execute()
                            op = "updated"
                        else:
                            out["unchanged"] += 1
                            continue
                        if not (resp or {}).get("id"):
                            raise RuntimeError("Respuesta de la API sin id de evento")
                        e.google_event_id, e.google_sync_status = resp["id"], "sincronizado"
                        e.google_synced_sequence, e.google_last_error = e.sequence, None
                        out[op] += 1
                    elif e.google_event_id and e.google_sync_status != "eliminado":
                        try:
                            svc.events().delete(calendarId=cal_id, eventId=e.google_event_id).execute()
                        except Exception as exc:  # noqa: BLE001
                            if http_status(exc) not in (404, 410):
                                raise
                        e.google_sync_status, e.google_last_error = "eliminado", None
                        e.google_synced_sequence = e.sequence
                        out["removed"] += 1
                    else:
                        out["unchanged"] += 1
                except Exception as exc:  # noqa: BLE001
                    code = http_status(exc)
                    e.google_sync_status = {401: "requiere_reconexion", 403: "sin_permiso", 404: "eliminado_externamente",
                                            429: "limite_tasa"}.get(code, "error")
                    e.google_last_error = redact(f"{code or type(exc).__name__}: {exc}", 300)
                    out["errors"] += 1
                    if code in (401, 403):
                        out["messages"].append("Sin permiso sobre el calendario: compártalo con la cuenta de servicio "
                                               "(«Hacer cambios en eventos»).")
                        break
                    if code is None:  # sin respuesta HTTP: red, credencial o token; no tiene sentido seguir
                        out["messages"].append(f"No se pudo comunicar con Google ({type(exc).__name__}). "
                                               "Revise la conexión y la credencial; reintente con «Sincronizar ahora».")
                        break
        outcome = "ok" if out["errors"] == 0 else "error"
        self.audit.record("google_calendar", "sincronizar_calendario", outcome, {"actor": actor, "calendar": "configurado"},
                          {k: v for k, v in out.items() if k != "messages"}, ["google.calendar.events"])
        return out


# ---------------------------------------------------------------------------------------------------------
# Sincronización del CALENDARIO PROPIO hacia Google Calendar (recordatorios aprobados por una persona).
# El calendario de Google es una proyección: nunca se lee de vuelta para cambiar estados.
# ---------------------------------------------------------------------------------------------------------
def own_event_google_id(event_id: str) -> str:
    return "ce" + event_id.replace("-", "").lower()  # base32hex válido


def own_event_body(e, with_id: bool = False) -> dict:
    body = {
        "summary": e.title,
        "description": (e.description or "") + "\n\nRecordatorio creado por Clarifica tras aprobación humana. "
                                                "Mover o borrar este evento no cambia el estado del pendiente.",
        "start": {"dateTime": e.start_utc.isoformat(), "timeZone": "UTC"},
        "end": {"dateTime": e.end_utc.isoformat(), "timeZone": "UTC"},
        "reminders": {"useDefault": False, "overrides": [{"method": "popup", "minutes": 10}]},
        "extendedProperties": {"private": {"clarifica_event_id": e.id, "clarifica_task_id": e.task_id or ""}},
    }
    if with_id:
        body["id"] = own_event_google_id(e.id)
    return body
