"""Configuración central. Todo se lee de variables de entorno (.env opcional)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)

DISPLAY_TZ = ZoneInfo(os.getenv("DISPLAY_TZ", "America/Guatemala"))


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "si", "sí"}


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'data' / 'app.db'}")
    )
    llm_provider: str = field(default_factory=lambda: os.getenv("LLM_PROVIDER", "none").lower())
    llm_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", ""))
    llm_api_key: str = field(default_factory=lambda: os.getenv("LLM_API_KEY", ""))
    transcription_model: str = field(
        default_factory=lambda: os.getenv("TRANSCRIPTION_MODEL", "openai/whisper-large-v3-turbo")
    )
    google_enabled: bool = field(default_factory=lambda: _bool("GOOGLE_CALENDAR_ENABLED"))
    google_credentials_file: str = field(
        default_factory=lambda: os.getenv("GOOGLE_CREDENTIALS_FILE", str(Path.home() / ".dsaw_agentes" / "credentials.json"))
    )
    google_token_file: str = field(
        default_factory=lambda: os.getenv("GOOGLE_TOKEN_FILE", str(Path.home() / ".dsaw_agentes" / "token.json"))
    )
    google_calendar_id: str = field(default_factory=lambda: os.getenv("GOOGLE_CALENDAR_ID", "").strip() or "primary")
    # oauth (usuario, app de escritorio) | service_account (servidor publicado + calendario compartido)
    google_auth_mode: str = field(default_factory=lambda: os.getenv("GOOGLE_AUTH_MODE", "oauth").lower())
    google_service_account_json: str = field(default_factory=lambda: os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", ""))
    google_service_account_file: str = field(default_factory=lambda: os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", ""))
    google_autosync: bool = field(default_factory=lambda: _bool("GOOGLE_AUTOSYNC", True))
    app_access_code: str = field(default_factory=lambda: os.getenv("APP_ACCESS_CODE", ""))
    stale_days: int = field(default_factory=lambda: int(os.getenv("STALE_DAYS", "3")))
    due_soon_hours: int = field(default_factory=lambda: int(os.getenv("DUE_SOON_HOURS", "48")))
    team_members: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            m.strip() for m in os.getenv("TEAM_MEMBERS", "").split(",") if m.strip()
        )
    )

    @property
    def llm_enabled(self) -> bool:
        return self.llm_provider not in {"", "none"} and bool(self.llm_api_key) and bool(self.llm_model)

    @property
    def mode_label(self) -> str:
        if self.llm_enabled:
            return f"LLM activo ({self.llm_provider}:{self.llm_model})"
        return "Motor de reglas (sin LLM externo)"


def get_settings() -> Settings:
    return Settings()
