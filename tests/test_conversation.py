"""Tests for one turn of conversation: prompt, model call, history, fallback."""

import logging

from src.config import Settings
from src.conversation import answer
from src.languages import prompts
from src.session import SessionStore


class FakeLLM:
    def __init__(self, reply="We have nine in the morning open.", error=None):
        self.reply = reply
        self.error = error
        self.calls = []

    def answer(
        self,
        *,
        system_prompt,
        history,
        user_text,
        fallback="",
        language=None,
        on_tool_result=None,
        should_stop=None,
    ):
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "history": list(history),
                "user_text": user_text,
                "language": language,
            }
        )
        if self.error is not None:
            raise self.error
        return self.reply


def turn(session, text, llm=None, settings=None):
    llm = llm or FakeLLM()
    settings = settings or Settings.from_env({"BUSINESS_NAME": "Bole Auto"})
    reply = answer(
        settings=settings,
        session=session,
        user_text=text,
        llm_factory=lambda: llm,
    )
    return reply, llm


def test_answer_returns_the_model_text():
    session = SessionStore().create("CA1")
    reply, llm = turn(session, "Do you have a table?")
    assert reply == "We have nine in the morning open."
    assert llm.calls[0]["user_text"] == "Do you have a table?"


def test_answer_records_both_turns_in_history():
    session = SessionStore().create("CA1")
    turn(session, "Do you have a table?")
    assert [item["role"] for item in session.history] == ["user", "model"]


def test_empty_text_gets_the_repeat_sentence_not_the_model():
    session = SessionStore().create("CA1")
    reply, llm = turn(session, "   ")
    assert reply == prompts.repeat_sentence("en-US")
    assert llm.calls == []


def test_model_error_returns_the_language_fallback():
    session = SessionStore().create("CA2", language="am-ET")
    reply, _ = turn(session, "ሰላም", llm=FakeLLM(error=RuntimeError("boom")))
    assert reply == prompts.fallback_sentence("am-ET")


def test_blank_model_reply_returns_the_fallback():
    session = SessionStore().create("CA3")
    reply, _ = turn(session, "hello", llm=FakeLLM(reply="   "))
    assert reply == prompts.fallback_sentence("en-US")


def test_switched_session_answers_with_the_amharic_prompt():
    session = SessionStore().create("CA5")
    session.switch_language("am-ET")
    reply, llm = turn(session, "ሰላም")
    prompt = llm.calls[0]["system_prompt"]
    assert "Amharic" in prompt
    assert "am-ET" in prompt
    assert reply == "We have nine in the morning open."


def test_the_session_language_is_passed_to_the_model():
    session = SessionStore().create("CA7", language="am-ET")
    _, llm = turn(session, "ሰላም")
    assert llm.calls[0]["language"] == "am-ET"


def test_answer_logs_the_turn_duration_for_latency(caplog):
    session = SessionStore().create("CA9")
    with caplog.at_level(logging.INFO, logger="voice-agent"):
        turn(session, "hello")
    assert "turn_seconds" in caplog.text
    assert "CA9" in caplog.text


def test_system_prompt_names_the_business_and_language():
    session = SessionStore().create("CA4")
    reply, llm = turn(session, "hello")
    prompt = llm.calls[0]["system_prompt"]
    assert "Bole Auto" in prompt
    assert "English" in prompt
    assert reply


def test_an_interrupted_turn_is_not_recorded_in_history():
    session = SessionStore().create("CB1")

    class InterruptingLLM(FakeLLM):
        def answer(self, **kwargs):
            session.mark_interrupted()
            return "an answer the caller never heard"

    reply, _ = turn(session, "hello", llm=InterruptingLLM())
    assert reply == "an answer the caller never heard"
    assert session.history == []


def test_a_tool_note_is_recorded_between_the_two_turns():
    session = SessionStore().create("CB2")

    class ToolUsingLLM(FakeLLM):
        def answer(self, *, on_tool_result=None, **kwargs):
            if on_tool_result is not None:
                on_tool_result(
                    "book_appointment", "Okay, I booked Sara for two on 2030-01-15 at 11:00."
                )
            return "Booked."

    turn(session, "book it", llm=ToolUsingLLM())
    assert [item["role"] for item in session.history] == ["user", "tool", "model"]
    note = session.history[1]["text"]
    assert note.startswith("book_appointment:")
    assert "11:00" in note


def test_a_long_tool_note_is_shortened():
    session = SessionStore().create("CB3")

    class ChattyLLM(FakeLLM):
        def answer(self, *, on_tool_result=None, **kwargs):
            on_tool_result("send_sms", "x" * 500)
            return "Sent."

    turn(session, "send it", llm=ChattyLLM())
    note = session.history[1]["text"]
    assert note.startswith("send_sms:")
    assert len(note) <= 160


def test_the_turn_passes_the_interrupt_state_as_the_stop_check():
    session = SessionStore().create("CB4")
    seen = {}

    class RecordingLLM(FakeLLM):
        def answer(self, *, should_stop=None, **kwargs):
            seen["before"] = should_stop() if should_stop else None
            session.mark_interrupted()
            seen["after"] = should_stop() if should_stop else None
            return "ok"

    turn(session, "hello", llm=RecordingLLM())
    assert seen == {"before": False, "after": True}
