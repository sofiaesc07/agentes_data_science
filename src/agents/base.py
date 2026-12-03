"""Clase base de agentes: identidad, system prompt, política y contexto de ejecución."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from src.agents import governance
from src.agents.llm_adapter import LLMAdapter
from src.config import Settings
from src.db import Database
from src.repositories.audit import RunRecorder


@dataclass
class AgentContext:
    db: Database
    settings: Settings
    llm: LLMAdapter
    now: datetime
    correlation_id: str
    requested_by: str
    recorder: RunRecorder


class BaseAgent:
    name: str = ""
    display_name: str = ""
    provisional: bool = False
    system_prompt: str = ""

    @property
    def policy(self) -> governance.AgentPolicy:
        return governance.POLICIES[self.name]

    def use_tool(self, ctx: AgentContext, tool: str) -> None:
        """Toda herramienta pasa por aquí: si no está autorizada, se lanza GovernanceError."""
        governance.authorize_tool(self.name, tool)
        ctx.recorder.use_tool(tool)

    def run(self, action: str, payload: dict, ctx: AgentContext) -> dict:  # pragma: no cover - abstracto
        raise NotImplementedError
