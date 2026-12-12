"""Tests for the LLM wrapper: tool calls, timeouts and safe fallbacks."""

import time

from src.llm import VoiceLLM


class FakeResponse:
    def __init__(self, text=None, function_calls=None):
        self.text = text
        self.function_calls = function_calls or []


class FakeFunctionCall:
    def __init__(self, name, args):
        self.name = name
        self.args = args


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.models = self

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        return self.responses.pop(0)


def ask(llm, text="hello"):
    return llm.answer(
        system_prompt="be brief",
        history=[],
        user_text=text,
        fallback="Sorry, I could not answer.",
    )


def test_plain_answer_is_returned():
    llm = VoiceLLM(client=FakeClient([FakeResponse(text="We open at nine.")]))
    assert ask(llm) == "We open at nine."


def test_empty_model_answer_uses_fallback():
    llm = VoiceLLM(client=FakeClient([FakeResponse(text="   ")]))
    assert ask(llm) == "Sorry, I could not answer."


def test_tool_call_is_executed_then_answered():
    client = FakeClient(
        [
            FakeResponse(function_calls=[FakeFunctionCall("check_availability", {"date": "2030-01-15"})]),
            FakeResponse(text="We have nine in the morning open."),
        ]
    )
    llm = VoiceLLM(client=client)
    assert ask(llm) == "We have nine in the morning open."
    assert len(client.calls) == 2


def test_unknown_tool_does_not_break_the_turn():
    client = FakeClient(
        [
            FakeResponse(function_calls=[FakeFunctionCall("no_such_tool", {})]),
            FakeResponse(text="Let me help with that."),
        ]
    )
    llm = VoiceLLM(client=client)
    assert ask(llm) == "Let me help with that."


def test_slow_model_hits_the_timeout_and_returns_fallback():
    class SlowClient(FakeClient):
        def generate_content(self, **kwargs):
            time.sleep(1.5)
            return FakeResponse(text="too late")

    llm = VoiceLLM(client=SlowClient([]), timeout_seconds=0.2)
    started = time.monotonic()
    assert ask(llm) == "Sorry, I could not answer."
    assert time.monotonic() - started < 1.4


def test_client_error_returns_fallback():
    class BrokenClient(FakeClient):
        def generate_content(self, **kwargs):
            raise RuntimeError("provider down")

    llm = VoiceLLM(client=BrokenClient([]))
    assert ask(llm) == "Sorry, I could not answer."


def test_missing_api_key_returns_fallback_instead_of_raising():
    llm = VoiceLLM(api_key=None)
    assert ask(llm) == "Sorry, I could not answer."


def test_tool_loop_stops_after_max_rounds():
    calls = [FakeResponse(function_calls=[FakeFunctionCall("check_availability", {"date": "2030-01-15"})]) for _ in range(10)]
    client = FakeClient(calls)
    llm = VoiceLLM(client=client, max_tool_rounds=2)
    assert ask(llm) == "Sorry, I could not answer."
    assert len(client.calls) == 2


def test_tool_dispatch_can_be_injected():
    seen = []
    client = FakeClient(
        [
            FakeResponse(function_calls=[FakeFunctionCall("check_availability", {"date": "2030-01-15"})]),
            FakeResponse(text="We have nine open."),
        ]
    )

    def dispatch(name, args):
        seen.append((name, args))
        return "nine"

    llm = VoiceLLM(client=client, dispatch=dispatch)
    assert ask(llm) == "We have nine open."
    assert seen == [("check_availability", {"date": "2030-01-15"})]


def test_close_can_be_called_twice():
    llm = VoiceLLM(client=FakeClient([]))
    llm.close()
    llm.close()


def test_the_turn_language_reaches_a_tool():
    seen = []
    client = FakeClient(
        [
            FakeResponse(function_calls=[FakeFunctionCall("book_appointment", {"date": "2030-01-15"})]),
            FakeResponse(text="Booked."),
        ]
    )

    def dispatch(name, args):
        seen.append((name, args))
        return "booked"

    llm = VoiceLLM(client=client, dispatch=dispatch)
    llm.answer(
        system_prompt="be brief",
        history=[],
        user_text="book it",
        fallback="sorry",
        language="am-ET",
    )
    assert seen == [("book_appointment", {"date": "2030-01-15", "language": "am-ET"})]


def test_history_is_sent_to_the_model():
    client = FakeClient([FakeResponse(text="ok")])
    llm = VoiceLLM(client=client)
    llm.answer(
        system_prompt="be brief",
        history=[{"role": "user", "text": "earlier"}, {"role": "model", "text": "reply"}],
        user_text="now",
        fallback="sorry",
    )
    contents = client.calls[0]["contents"]
    assert "now" in str(contents)
    assert "earlier" in str(contents)
