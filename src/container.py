"""Composición de dependencias (una sola instancia por proceso Streamlit)."""
from __future__ import annotations

from dataclasses import dataclass

from src.agents.llm_adapter import LLMAdapter
from src.agents.orchestrator import Orchestrator
from src.config import Settings, get_settings
from src.db import Database
from src.repositories.audit import AuditRepository
from src.services.approval_service import ApprovalService
from src.services.google_calendar import GoogleCalendarService
from src.services.impact_service import ImpactService
from src.services.request_service import RequestService
from src.services.task_service import TaskService


@dataclass
class Container:
    settings: Settings
    db: Database
    audit: AuditRepository
    tasks: TaskService
    orchestrator: Orchestrator
    google: GoogleCalendarService
    approvals: ApprovalService
    impact: ImpactService
    requests: RequestService


def build_container(settings: Settings | None = None, db_url: str | None = None,
                    google_factory=None, llm: LLMAdapter | None = None) -> Container:
    settings = settings or get_settings()
    db = Database(db_url or settings.database_url)
    db.init_schema()
    audit = AuditRepository(db)
    tasks = TaskService(db, audit)
    google = GoogleCalendarService(db, audit, settings, google_factory)
    requests = RequestService(db, audit, tasks)
    return Container(settings, db, audit, tasks, Orchestrator(db, audit, settings, llm, requests=requests), google,
                     ApprovalService(db, audit, tasks, settings, google, requests), ImpactService(db, audit), requests)
