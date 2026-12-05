"""Adaptador LLM opcional. Sin clave configurada, `available` es False y los agentes
usan reglas deterministas. La salida del LLM SIEMPRE se valida con Pydantic y con
comprobaciones contra el texto fuente antes de usarse.

Proveedores: anthropic | openai | openrouter (API HTTP oficial). Solo librería estándar (urllib).
Probado con OpenRouter y anthropic/claude-haiku-5.5 sobre las 10 solicitudes de ejemplo;
las pruebas usan un transporte simulado.
"""

from __future__ import annotations

import json
import re
import urllib.request
from collections.abc import Callable

from src.config import Settings

Transport = Callable[[str, dict, dict], dict]

# OpenRouter expone la misma API de chat que OpenAI.
_CHAT_COMPLETIONS = {
    "openai": "https://api.openai.com/v1/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
}


def _http_post(url: str, headers: dict, body: dict) -> dict:
    # Las URL son las constantes de cada proveedor, nunca un dato de la solicitud.
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")  # noqa: S310
    # 120 s alcanza para transcribir reuniones de varios minutos.
    with urllib.request.urlopen(req, timeout=120) as resp:  # noqa: S310
        return json.loads(resp.read().decode())


class LLMAdapter:
    def __init__(self, settings: Settings, transport: Transport | None = None):
        self.settings = settings
        self.transport = transport or _http_post
        self.last_usage: dict = {}

    @property
    def available(self) -> bool:
        return self.settings.llm_enabled

    def complete(self, system: str, user: str, max_tokens: int = 1200) -> str | None:
        if not self.available:
            return None
        p = self.settings.llm_provider
        try:
            if p == "anthropic":
                data = self.transport(
                    "https://api.anthropic.com/v1/messages",
                    {
                        "x-api-key": self.settings.llm_api_key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                    {
                        "model": self.settings.llm_model,
                        "max_tokens": max_tokens,
                        "system": system,
                        "messages": [{"role": "user", "content": user}],
                    },
                )
                self.last_usage = data.get("usage", {})
                return "".join(
                    b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"
                )
            if p in _CHAT_COMPLETIONS:
                body = {
                    "model": self.settings.llm_model,
                    "max_tokens": max_tokens,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                }
                if p == "openrouter":
                    # Con razonamiento, Haiku 5.5 gastaba todo max_tokens pensando y no respondía.
                    body["reasoning"] = {"enabled": False}
                data = self.transport(
                    _CHAT_COMPLETIONS[p],
                    {
                        "Authorization": f"Bearer {self.settings.llm_api_key}",
                        "Content-Type": "application/json",
                    },
                    body,
                )
                self.last_usage = data.get("usage", {})
                choice = data["choices"][0]
                if not choice["message"].get("content"):
                    raise LLMError(f"Respuesta vacía (finish_reason={choice.get('finish_reason')})")
                return choice["message"]["content"]
        # OSError cubre URLError, TimeoutError y los cortes de conexión (ConnectionResetError).
        except (OSError, KeyError, ValueError) as exc:
            raise LLMError(f"Fallo del proveedor LLM: {type(exc).__name__}") from exc
        raise LLMError(f"Proveedor LLM no soportado: {p}")

    def transcribe(self, audio_b64: str, fmt: str) -> dict:
        """Transcribe una grabación con OpenRouter. Devuelve el texto, los segundos y el costo."""
        if not (self.available and self.settings.llm_provider == "openrouter"):
            raise LLMError("la transcripción requiere el LLM por OpenRouter")
        try:
            data = self.transport(
                "https://openrouter.ai/api/v1/audio/transcriptions",
                {
                    "Authorization": f"Bearer {self.settings.llm_api_key}",
                    "Content-Type": "application/json",
                },
                {
                    "model": self.settings.transcription_model,
                    "input_audio": {"data": audio_b64, "format": fmt},
                    "language": "es",
                },
            )
            self.last_usage = data.get("usage", {})
            text = data["text"].strip()
        except (OSError, KeyError, ValueError, AttributeError) as exc:
            raise LLMError(f"Fallo de la transcripción: {type(exc).__name__}") from exc
        if not text:
            raise LLMError("la transcripción salió vacía")
        return {
            "text": text,
            "seconds": self.last_usage.get("seconds"),
            "cost": self.last_usage.get("cost"),
        }

    @staticmethod
    def extract_json(text: str | None):
        if not text:
            return None
        m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
        raw = m.group(1) if m else text
        start = min([i for i in (raw.find("["), raw.find("{")) if i >= 0], default=-1)
        if start < 0:
            return None
        try:
            return json.loads(raw[start:])
        except json.JSONDecodeError:
            end = max(raw.rfind("]"), raw.rfind("}"))
            try:
                return json.loads(raw[start : end + 1])
            except json.JSONDecodeError:
                return None


class LLMError(Exception):
    pass
