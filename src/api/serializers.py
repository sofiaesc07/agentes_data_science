"""Conversión de entidades SQLAlchemy a JSON para la API."""
from __future__ import annotations

import json

from src.models import AgentRun, CalendarEvent, ClarificationRound, ProposedAction, Request, SpecVersion, Task
from src.services.task_service import ALLOWED_TRANSITIONS, is_overdue


def iso(dt):
    return dt.isoformat() if dt else None


def task(t: Task) -> dict:
    return {"id": t.id, "title": t.title, "description": t.description, "owner": t.owner, "priority": t.priority,
            "status": t.status, "due_at_utc": iso(t.due_at_utc), "created_at_utc": iso(t.created_at_utc),
            "updated_at_utc": iso(t.updated_at_utc), "completed_at_utc": iso(t.completed_at_utc),
            "last_checked_at_utc": iso(t.last_checked_at_utc), "source": t.source, "revision": t.revision,
            "request_id": t.request_id, "kind": t.kind, "field_key": t.field_key, "answer": t.answer,
            "answered_at_utc": iso(t.answered_at_utc), "overdue": is_overdue(t),
            "allowed_transitions": sorted(ALLOWED_TRANSITIONS.get(t.status, []))}


def request(r: Request, spec: SpecVersion | None = None, counts: dict | None = None) -> dict:
    return {"id": r.id, "case_id": r.case_id, "title": r.title, "requester": r.requester, "channel": r.channel,
            "status": r.status, "received_at_utc": iso(r.received_at_utc), "created_at_utc": iso(r.created_at_utc),
            "created_by": r.created_by, "approved_at_utc": iso(r.approved_at_utc), "approved_by": r.approved_by,
            "approved_with_pending": r.approved_with_pending, "is_evaluation": r.is_evaluation, "is_demo": r.is_demo,
            "revision": r.revision, "coverage_pct": spec.coverage_pct if spec else None,
            "spec_version": spec.version if spec else None, **(counts or {})}


def spec(sv: SpecVersion) -> dict:
    return {"id": sv.id, "version": sv.version, "coverage_pct": sv.coverage_pct, "approved": sv.approved,
            "created_at_utc": iso(sv.created_at_utc), "spec": json.loads(sv.spec_json),
            "missing": json.loads(sv.missing_json), "issues": json.loads(sv.issues_json),
            "correlation_id": sv.correlation_id}


def round_(rd: ClarificationRound) -> dict:
    return {"id": rd.id, "number": rd.number, "task_ids": json.loads(rd.task_ids_json), "message_text": rd.message_text,
            "sent_by": rd.sent_by, "sent_at_utc": iso(rd.sent_at_utc)}


def event(e: CalendarEvent) -> dict:
    return {"id": e.id, "task_id": e.task_id, "request_id": e.request_id, "title": e.title,
            "description": e.description, "start_utc": iso(e.start_utc), "end_utc": iso(e.end_utc), "kind": e.kind,
            "status": e.status, "created_by": e.created_by, "sequence": e.sequence,
            "google_sync_status": e.google_sync_status, "google_last_error": e.google_last_error}


def proposal(p: ProposedAction) -> dict:
    return {"id": p.id, "task_id": p.task_id, "agent": p.agent, "action_type": p.action_type,
            "payload": json.loads(p.payload_json), "rationale": p.rationale, "status": p.status,
            "requested_at": iso(p.requested_at), "decided_by": p.decided_by, "decided_at": iso(p.decided_at),
            "decision_note": p.decision_note, "correlation_id": p.correlation_id}


def run(r: AgentRun) -> dict:
    return {"id": r.id, "correlation_id": r.correlation_id, "agent": r.agent_name, "action": r.action,
            "input": r.input_summary, "output": r.output_summary, "tools": json.loads(r.tools_json or "[]"),
            "started_at": iso(r.started_at), "finished_at": iso(r.finished_at), "duration_ms": r.duration_ms,
            "outcome": r.outcome, "error": r.error_message}
