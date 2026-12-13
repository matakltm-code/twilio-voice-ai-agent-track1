"""One turn of conversation: caller text in, speakable answer out.

This module knows the order of a turn (prompt, model, history, fallback) but
nothing about Twilio, sockets or HTTP. `src/relay.py` calls it per turn.
"""

from __future__ import annotations

import logging
import time
from typing import Callable

from src.config import Settings
from src.languages import prompts
from src.session import CallSession

logger = logging.getLogger("voice-agent")

LLMFactory = Callable[[], object]

# One short line per tool call, so a later turn knows what was booked or sent.
TOOL_NOTE_CHARS = 160


def _tool_note(name: str, result: str) -> str:
    """A compact, plain-text note about one tool outcome."""
    text = " ".join(str(result or "").split())
    return f"{str(name or '').strip()}: {text}".strip()[:TOOL_NOTE_CHARS]


def answer(
    *,
    settings: Settings,
    session: CallSession,
    user_text: str,
    llm_factory: LLMFactory,
) -> str:
    """Return one speakable sentence for this caller turn. Never raises."""
    language = session.language
    fallback = prompts.fallback_sentence(language)
    text = (user_text or "").strip()

    if not text:
        return prompts.repeat_sentence(language)

    session.start_turn()
    started = time.perf_counter()
    history_start = len(session.history)
    session.add_turn("user", text)

    def note(name: str, result: str) -> None:
        session.add_turn("tool", _tool_note(name, result))

    try:
        llm = llm_factory()
        reply = llm.answer(
            system_prompt=prompts.build_system_prompt(language, settings.business_name),
            history=session.history,
            user_text=text,
            fallback=fallback,
            language=language,
            on_tool_result=note,
            should_stop=lambda: session.interrupted,
        )
    except Exception:  # noqa: BLE001 - keep the line alive
        logger.exception("answer failed for %s", session.call_sid)
        reply = fallback

    reply = (reply or "").strip() or fallback
    if session.interrupted:
        # The caller spoke over us: drop this turn so no later turn believes it.
        del session.history[history_start:]
        logger.info("turn dropped after interruption: %s", session.call_sid)
        return reply

    session.add_turn("model", reply)
    # One line per turn, so a live call shows where the seconds go.
    logger.info(
        "turn_seconds call=%s seconds=%.3f language=%s",
        session.call_sid,
        time.perf_counter() - started,
        language,
    )
    return reply
