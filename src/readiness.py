"""Pre-flight check for a deployment: what is missing before a real call.

The report names environment variables. It never returns their values, so it
is safe to read from a browser or a log line.
"""

from __future__ import annotations

import os
from typing import Mapping

from src.config import Settings

SMS_NAMES = ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_PHONE_NUMBER")


def report(settings: Settings, env: Mapping[str, str] | None = None) -> dict:
    """Return the blockers and warnings for this deployment.

    A blocker stops a usable call: no public URL, or no model key. A warning
    still lets the call run: without the SMS settings the booking is saved but
    no text message is sent.
    """
    source = os.environ if env is None else env
    blocking: list[dict] = []
    warnings: list[dict] = []

    try:
        settings.ws_url()
    except ValueError:
        blocking.append(
            _item(
                "public_url",
                "PUBLIC_BASE_URL (or TWILIO_APP_HOST) is missing or is not an "
                "http(s) URL. Twilio cannot open the socket without it.",
            )
        )

    if not settings.gemini_api_key.strip():
        blocking.append(
            _item(
                "gemini_key",
                "GEMINI_API_KEY is not set. Every answer would be the spoken "
                "fallback sentence.",
            )
        )

    missing = [name for name in SMS_NAMES if not _value(source, name)]
    if missing:
        warnings.append(
            _item(
                "sms",
                "Without "
                + ", ".join(missing)
                + " the agent still answers and books, but it cannot send the "
                "booking text message.",
            )
        )

    return {"ready": not blocking, "blocking": blocking, "warnings": warnings}


def _item(name: str, detail: str) -> dict:
    """One entry of the report: what is missing, and what it stops."""
    return {"name": name, "detail": detail}


def _value(source: Mapping[str, str], name: str) -> str:
    return str(source.get(name) or "").strip()
