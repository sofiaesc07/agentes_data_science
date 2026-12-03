"""Acceso a datos de tareas, historial, comentarios, enlaces de calendario y propuestas."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from src.models import (
    CalendarLink, ProposedAction, Task, TaskComment, TaskStatusHistory, TERMINAL_STATUSES, utcnow,
)


class NotFoundError(Exception):
    pass


class ConcurrencyError(Exception):
    """La tarea cambió desde que se leyó (revision distinta)."""


class TaskRepository:
    def __init__(self, session: Session):
        self.s = session

    # --- tareas ---
    def get(self, task_id: str) -> Task:
        t = self.s.get(Task, task_id)
        if t is None:
            raise NotFoundError(f"Tarea {task_id} no existe")
        return t

    def list(self, status: list[str] | None = None, owner: str | None = None,
             include_terminal: bool = True) -> list[Task]:
        q = select(Task).order_by(Task.due_at_utc.is_(None), Task.due_at_utc, Task.created_at_utc)
        if status:
            q = q.where(Task.status.in_(status))
        if owner:
            q = q.where(Task.owner == owner)
        if not include_terminal:
            q = q.where(Task.status.not_in(TERMINAL_STATUSES))
        return list(self.s.scalars(q))

    def add(self, task: Task) -> Task:
        self.s.add(task)
        self.s.flush()
        return task

    def update_with_revision(self, task_id: str, expected_revision: int, values: dict[str, Any]) -> Task:
        values = dict(values)
        values["revision"] = expected_revision + 1
        values["updated_at_utc"] = utcnow()
        res = self.s.execute(
            update(Task)
            .where(Task.id == task_id, Task.revision == expected_revision)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        if res.rowcount != 1:
            self.get(task_id)  # lanza NotFound si no existe
            raise ConcurrencyError(
                "La tarea fue modificada por otra persona o proceso. Recarga y vuelve a intentar."
            )
        self.s.expire_all()
        return self.get(task_id)

    def mark_checked(self, task_ids: list[str], when: datetime) -> None:
        if task_ids:
            self.s.execute(update(Task).where(Task.id.in_(task_ids)).values(last_checked_at_utc=when))

    # --- historial / comentarios ---
    def add_history(self, **kw: Any) -> TaskStatusHistory:
        h = TaskStatusHistory(**kw)
        self.s.add(h)
        return h

    def history(self, task_id: str | None = None) -> list[TaskStatusHistory]:
        q = select(TaskStatusHistory).order_by(TaskStatusHistory.changed_at_utc)
        if task_id:
            q = q.where(TaskStatusHistory.task_id == task_id)
        return list(self.s.scalars(q))

    def last_history(self, task_id: str) -> TaskStatusHistory | None:
        return self.s.scalar(
            select(TaskStatusHistory).where(TaskStatusHistory.task_id == task_id)
            .order_by(TaskStatusHistory.changed_at_utc.desc()).limit(1)
        )

    def add_comment(self, task_id: str, author: str, body: str) -> TaskComment:
        c = TaskComment(task_id=task_id, author=author, body=body)
        self.s.add(c)
        return c

    def comments(self, task_id: str) -> list[TaskComment]:
        return list(self.s.scalars(
            select(TaskComment).where(TaskComment.task_id == task_id).order_by(TaskComment.created_at_utc)
        ))

    # --- calendario ---
    def calendar_link(self, task_id: str, provider: str) -> CalendarLink | None:
        return self.s.scalar(select(CalendarLink).where(
            CalendarLink.task_id == task_id, CalendarLink.provider == provider))

    def calendar_links(self) -> list[CalendarLink]:
        return list(self.s.scalars(select(CalendarLink)))

    def upsert_calendar_link(self, task_id: str, provider: str, **values: Any) -> CalendarLink:
        link = self.calendar_link(task_id, provider)
        if link is None:
            link = CalendarLink(task_id=task_id, provider=provider)
            self.s.add(link)
        for k, v in values.items():
            setattr(link, k, v)
        self.s.flush()
        return link

    # --- propuestas ---
    def add_proposal(self, p: ProposedAction) -> ProposedAction:
        self.s.add(p)
        self.s.flush()
        return p

    def get_proposal(self, pid: str) -> ProposedAction:
        p = self.s.get(ProposedAction, pid)
        if p is None:
            raise NotFoundError(f"Propuesta {pid} no existe")
        return p

    def pending_with_key(self, dedupe_key: str) -> ProposedAction | None:
        return self.s.scalar(select(ProposedAction).where(
            ProposedAction.dedupe_key == dedupe_key, ProposedAction.status == "pending"))

    def proposals(self, status: str | None = None) -> list[ProposedAction]:
        q = select(ProposedAction).order_by(ProposedAction.requested_at.desc())
        if status:
            q = q.where(ProposedAction.status == status)
        return list(self.s.scalars(q))
