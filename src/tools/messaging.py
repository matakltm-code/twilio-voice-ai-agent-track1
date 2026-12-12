"""The SMS tool: one short text message to the caller's phone.

The provider is one plain function `sender(to, body)`. By default it calls the
Twilio Messages API with `httpx`; tests pass a fake. A missing provider, a bad
number or a provider error all become a spoken sentence, never an exception.

[TO VERIFY IN LIVE TEST / DOCS] The Twilio Messages API path, the form field
names and the success response. No real text message has been sent yet.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Callable

logger = logging.getLogger("voice-agent")

Sender = Callable[[str, str], None]

ENV_ACCOUNT_SID = "TWILIO_ACCOUNT_SID"
ENV_AUTH_TOKEN = "TWILIO_AUTH_TOKEN"
ENV_FROM_NUMBER = "TWILIO_PHONE_NUMBER"
MESSAGES_URL = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
MAX_BODY_CHARS = 300

SCHEMA: dict = {
    "name": "send_sms",
    "description": (
        "Send a short text message to the caller. Use it to confirm a booking "
        "or to send details the caller asked for."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "phone": {
                "type": "string",
                "description": "The caller's phone number, in international form, for example +251911000111.",
            },
            "message": {
                "type": "string",
                "description": "The text to send. Keep it under 300 characters.",
            },
        },
        "required": ["phone", "message"],
    },
}

_sender: Sender | None = None


class SmsNotConfigured(RuntimeError):
    """The server has no SMS provider settings."""


def set_sms_sender(sender: Sender | None) -> None:
    """Use this sender for every text. None means the built-in Twilio sender."""
    global _sender
    _sender = sender


def reset_default_sender() -> None:
    """Forget the current sender, so the next text builds a fresh default."""
    set_sms_sender(None)


def deliver(phone: str = "", message: str = "") -> bool:
    """Send one text. True when the provider took it. Never raises."""
    to = clean_phone(phone)
    body = clean_body(message)
    if to is None or body is None:
        return False
    sender = _sender or _twilio_sender
    try:
        sender(to, body)
    except Exception:  # noqa: BLE001 - an SMS must never break the call
        logger.warning("text message failed", exc_info=True)
        return False
    return True


def send_sms(phone: str = "", message: str = "") -> str:
    """Send a text and return one speakable sentence for the caller."""
    to = clean_phone(phone)
    body = clean_body(message)
    if to is None:
        return "Which phone number should I send the text to?"
    if body is None:
        return "What should the text message say?"
    if not deliver(to, body):
        return "Sorry, I could not send the text message just now. I still have your details."
    return "I sent the details to your phone as a text message."


def clean_phone(raw: object) -> str | None:
    """Return a number that starts with + and has 7 to 15 digits, else None."""
    if not isinstance(raw, str):
        return None
    text = re.sub(r"[\s\-().]", "", raw.strip())
    if not text.startswith("+"):
        return None
    digits = text[1:]
    if not digits.isdigit() or not 7 <= len(digits) <= 15:
        return None
    return f"+{digits}"


def clean_body(raw: object) -> str | None:
    """Return a usable message body, or None when there is nothing to say."""
    if not isinstance(raw, str):
        return None
    text = " ".join(raw.split())
    if not text:
        return None
    return text[:MAX_BODY_CHARS]


def _twilio_sender(to: str, body: str) -> None:
    """Send one text through the Twilio Messages API."""
    sid = (os.environ.get(ENV_ACCOUNT_SID) or "").strip()
    token = (os.environ.get(ENV_AUTH_TOKEN) or "").strip()
    from_number = (os.environ.get(ENV_FROM_NUMBER) or "").strip()
    if not (sid and token and from_number):
        raise SmsNotConfigured("the SMS provider settings are missing")

    import httpx

    response = httpx.post(
        MESSAGES_URL.format(sid=sid),
        auth=(sid, token),
        data={"To": to, "From": from_number, "Body": body},
        timeout=10.0,
    )
    response.raise_for_status()
