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

from src import conversation, languages
from src.config import Settings
from src.languages import prompts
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


def detected_tag(message: dict) -> str | None:
    """The strict registry code for the speech provider's `lang`, if any."""
    return languages.match_tag(str(message.get("lang") or ""))


def switch_language_message(code: str) -> dict:
    """Ask Twilio to change STT and TTS to the new language.

    [TO VERIFY IN LIVE TEST / DOCS] exact `switch language` message shape and
    field names. The `lang` field on each text reply is the confirmed part.
    """
    return {
        "type": "switchLanguage",
        "language": code,
        "ttsLanguage": code,
        "transcriptionLanguage": code,
    }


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
                text = prompt_text(message)
                requested = languages.spoken_request(text)
                tag = detected_tag(message)

                if requested and requested != session.language:
                    # The caller named a language: switch, confirm in it, and do
                    # not send the bare language word to the model.
                    session.switch_language(requested)
                    await websocket.send_json(switch_language_message(requested))
                    token = prompts.switch_sentence(requested)
                elif message.get("lang") and tag is None and not session.history:
                    # The provider heard a language we do not have. Answer in
                    # English and name the two languages we speak.
                    token = prompts.unsupported_sentence()
                else:
                    if tag and tag != session.language and session.note_detected_language(tag):
                        session.switch_language(tag)
                        await websocket.send_json(switch_language_message(tag))
                    token = await run_in_threadpool(
                        responder,
                        settings=settings,
                        session=session,
                        user_text=text,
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
