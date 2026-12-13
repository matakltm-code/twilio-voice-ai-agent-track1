"""Settings for the voice agent. All values come from the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping

DEFAULT_LANGUAGE = "en-US"
DEFAULT_BUSINESS_NAME = "Habesha Services"
DEFAULT_MODEL = "gemini-2.5-flash"  # [TO VERIFY IN LIVE TEST / DOCS] model name
DEFAULT_TIMEOUT_SECONDS = 8.0
DEFAULT_TOOL_TIMEOUT_SECONDS = 5.0
DEFAULT_SESSION_MAX_AGE_SECONDS = 3600.0
DEFAULT_HTTP_HOST = "0.0.0.0"
DEFAULT_HTTP_PORT = 8000


@dataclass(frozen=True)
class Settings:
    """Runtime configuration. Never hold real secrets in source."""

    public_base_url: str = ""
    business_name: str = DEFAULT_BUSINESS_NAME
    default_language: str = DEFAULT_LANGUAGE
    gemini_model: str = DEFAULT_MODEL
    llm_timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    tool_timeout_seconds: float = DEFAULT_TOOL_TIMEOUT_SECONDS
    session_max_age_seconds: float = DEFAULT_SESSION_MAX_AGE_SECONDS
    http_host: str = DEFAULT_HTTP_HOST
    http_port: int = DEFAULT_HTTP_PORT
    gemini_api_key: str = ""

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        source = os.environ if env is None else env

        base = (source.get("PUBLIC_BASE_URL") or "").strip()
        if not base:
            host = (source.get("TWILIO_APP_HOST") or "").strip()
            base = f"https://{host}" if host else ""
        if base and "://" not in base:
            base = f"https://{base}"
        base = base.rstrip("/")

        return cls(
            public_base_url=base,
            business_name=(source.get("BUSINESS_NAME") or "").strip() or DEFAULT_BUSINESS_NAME,
            default_language=(source.get("DEFAULT_LANGUAGE") or "").strip() or DEFAULT_LANGUAGE,
            gemini_model=(source.get("GEMINI_MODEL") or "").strip() or DEFAULT_MODEL,
            llm_timeout_seconds=_positive_float(
                source.get("LLM_TIMEOUT_SECONDS"), DEFAULT_TIMEOUT_SECONDS
            ),
            tool_timeout_seconds=_positive_float(
                source.get("TOOL_TIMEOUT_SECONDS"), DEFAULT_TOOL_TIMEOUT_SECONDS
            ),
            session_max_age_seconds=_positive_float(
                source.get("SESSION_MAX_AGE_SECONDS"), DEFAULT_SESSION_MAX_AGE_SECONDS
            ),
            http_host=(source.get("HOST") or "").strip() or DEFAULT_HTTP_HOST,
            http_port=_port(source.get("PORT")),
            gemini_api_key=(source.get("GEMINI_API_KEY") or "").strip(),
        )

    def ws_url(self) -> str:
        """The ConversationRelay WebSocket URL for this deployment."""
        base = self.public_base_url.strip()
        if not base:
            raise ValueError(
                "PUBLIC_BASE_URL (or TWILIO_APP_HOST) is not set, so the WebSocket URL is unknown."
            )
        if base.startswith("https://"):
            return f"wss://{base[len('https://'):]}/ws"
        if base.startswith("http://"):
            return f"ws://{base[len('http://'):]}/ws"
        if base.startswith("wss://") or base.startswith("ws://"):
            return f"{base.rstrip('/')}/ws"
        raise ValueError("PUBLIC_BASE_URL must start with https:// or http://.")


def load_env(path: str | os.PathLike[str] | None = None) -> bool:
    """Read a `.env` file into the environment without replacing real values.

    Returns True when a file was found and read. A missing `python-dotenv`, a
    missing file or a bad file is not an error: the process starts with the
    real environment. `override=False` keeps a value from the shell, so tests
    and deployments stay predictable.
    """
    try:
        from dotenv import find_dotenv, load_dotenv
    except ImportError:  # pragma: no cover - the package is in requirements.txt
        return False

    try:
        target = path if path is not None else find_dotenv(usecwd=True)
        if not target:
            return False
        return bool(load_dotenv(dotenv_path=target, override=False))
    except (OSError, ValueError):
        return False


def _port(raw: str | None) -> int:
    """The listen port. A host that sets `PORT` (Cloud Run) wins; else 8000."""
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        return DEFAULT_HTTP_PORT
    return value if 1 <= value <= 65535 else DEFAULT_HTTP_PORT


def _positive_float(raw: str | None, default: float) -> float:
    try:
        value = float(str(raw).strip())
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default
