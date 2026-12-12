"""The ConversationRelay WebSocket loop.

Twilio sends JSON messages: `setup`, `prompt`, `interrupt` and others. This
module owns the message handling and the reply shape. It sends text only, so
Twilio does the speech work.
"""

from __future__ import annotations

import logging
from typing import Callable

from starlette.concurrency import run_in_threadpool
from starlette.websockets import WebSocket, WebSocketDisconnect

from src import conversation
from src.config import Settings
from src.session import SessionStore

logger = logging.getLogger("voice-agent")

SETUP = "setup"
PROMPT = "prompt"
INTERRUPT = "interrupt"
UNKNOWN_CALL = "unknown-call"

Responder = Callable[..., str]
LLMFactory = Callable[[], object]


def text_reply(token: str, language: str) -> dict:
    """The one message shape ConversationRelay accepts for spoken text."""
    return {"type": "text", "token": token, "last": True, "lang": language}


def call_sid_from(message: dict) -> str | None:
    return str(message.get("callSid") or "").strip() or None


def prompt_text(message: dict) -> str:
    return str(message.get("voicePrompt") or "")


async def serve(
    websocket: WebSocket,
    *,
    sessions: SessionStore,
    settings: Settings,
    llm_factory: LLMFactory,
    responder: Responder | None = None,
) -> None:
    """Serve one call until Twilio disconnects or the socket fails."""
    responder = responder or conversation.answer
    await websocket.accept()
    call_sid: str | None = None

    try:
        while True:
            message = await websocket.receive_json()
            message_type = message.get("type")

            if message_type == SETUP:
                call_sid = call_sid_from(message)
                if call_sid:
                    sessions.create(call_sid)
                continue

            if message_type == PROMPT:
                session = sessions.get_or_create(call_sid or UNKNOWN_CALL)
                token = await run_in_threadpool(
                    responder,
                    settings=settings,
                    session=session,
                    user_text=prompt_text(message),
                    llm_factory=llm_factory,
                )
                await websocket.send_json(text_reply(token, session.language))
                continue

            if message_type == INTERRUPT:
                session = sessions.get(call_sid or "")
                if session is not None:
                    session.mark_interrupted()
                continue

            # Unknown message types are ignored on purpose. A new Twilio message
            # kind must not break a live call.
    except WebSocketDisconnect:
        logger.info("caller disconnected: %s", call_sid)
    except Exception:  # noqa: BLE001 - a socket error must not leak or hang
        logger.exception("socket failed for %s", call_sid)
    finally:
        if call_sid:
            sessions.remove(call_sid)
