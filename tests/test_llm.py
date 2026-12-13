"""Tests for the LLM wrapper: tool calls, timeouts and safe fallbacks."""

import time

from src.llm import VoiceLLM
from src.tools import appointments, messaging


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


def test_tool_results_are_reported_to_the_turn():
    seen = []
    client = FakeClient(
        [
            FakeResponse(
                function_calls=[FakeFunctionCall("book_appointment", {"date": "2030-01-15"})]
            ),
            FakeResponse(text="Booked."),
        ]
    )
    llm = VoiceLLM(client=client, dispatch=lambda name, args: "Okay, I booked Sara for two.")
    llm.answer(
        system_prompt="be brief",
        history=[],
        user_text="book it",
        fallback="sorry",
        on_tool_result=lambda name, result: seen.append((name, result)),
    )
    assert seen == [("book_appointment", "Okay, I booked Sara for two.")]


def test_a_stopped_turn_does_not_run_a_tool():
    seen = []
    client = FakeClient(
        [
            FakeResponse(
                function_calls=[FakeFunctionCall("check_availability", {"date": "2030-01-15"})]
            )
        ]
    )

    def dispatch(name, args):
        seen.append(name)
        return "nine"

    llm = VoiceLLM(client=client, dispatch=dispatch)
    reply = llm.answer(
        system_prompt="be brief",
        history=[],
        user_text="hello",
        fallback="Sorry, I could not answer.",
        should_stop=lambda: True,
    )
    assert reply == "Sorry, I could not answer."
    assert seen == []
    assert client.calls == []


def test_tool_notes_from_earlier_turns_reach_the_model():
    client = FakeClient([FakeResponse(text="You booked eleven.")])
    llm = VoiceLLM(client=client)
    llm.answer(
        system_prompt="be brief",
        history=[{"role": "tool", "text": "book_appointment: I booked Sara at 11:00."}],
        user_text="what did I book?",
        fallback="sorry",
    )
    contents = str(client.calls[0]["contents"])
    assert "Tool result: book_appointment: I booked Sara at 11:00." in contents


class FakeSender:
    def __init__(self):
        self.sent = []

    def __call__(self, to, body):
        self.sent.append({"to": to, "body": body})


def test_a_hung_tool_is_capped_and_the_turn_still_answers():
    def hang(name, args):
        time.sleep(1.0)
        return "too late to speak"

    client = FakeClient(
        [
            FakeResponse(
                function_calls=[FakeFunctionCall("check_availability", {"date": "2030-01-15"})]
            ),
            FakeResponse(text="Let me check that again."),
        ]
    )
    llm = VoiceLLM(client=client, dispatch=hang, tool_timeout_seconds=0.1)
    started = time.monotonic()
    reply = ask(llm)
    assert reply == "Let me check that again."
    assert time.monotonic() - started < 0.8


def test_a_timed_out_tool_gives_the_model_a_sorry_sentence():
    def hang(name, args):
        time.sleep(1.0)
        return "too late to speak"

    notes = []
    client = FakeClient(
        [
            FakeResponse(
                function_calls=[FakeFunctionCall("check_availability", {"date": "2030-01-15"})]
            ),
            FakeResponse(text="Sorry, I could not check that."),
        ]
    )
    llm = VoiceLLM(client=client, dispatch=hang, tool_timeout_seconds=0.1)
    reply = llm.answer(
        system_prompt="be brief",
        history=[],
        user_text="is nine free?",
        fallback="Sorry, I could not answer.",
        on_tool_result=lambda name, result: notes.append((name, result)),
    )
    assert reply == "Sorry, I could not check that."
    assert [name for name, _ in notes] == ["check_availability"]
    sentence = notes[0][1]
    assert sentence.strip()
    assert "too late to speak" not in sentence
    assert "traceback" not in sentence.lower()
    assert "traceback" not in reply.lower()


def test_a_slow_tool_inside_the_cap_still_answers():
    client = FakeClient(
        [
            FakeResponse(
                function_calls=[FakeFunctionCall("check_availability", {"date": "2030-01-15"})]
            ),
            FakeResponse(text="Nine is free."),
        ]
    )
    llm = VoiceLLM(client=client, dispatch=lambda name, args: "nine", tool_timeout_seconds=2.0)
    assert ask(llm) == "Nine is free."


def test_the_tool_cap_has_a_positive_default():
    llm = VoiceLLM(client=FakeClient([]))
    assert llm.tool_timeout_seconds > 0


def test_a_full_booking_flow_books_a_slot_and_sends_one_text():
    sender = FakeSender()
    messaging.set_sms_sender(sender)
    client = FakeClient(
        [
            FakeResponse(
                function_calls=[
                    FakeFunctionCall(
                        "check_availability", {"date": "2030-01-15", "party_size": 2}
                    )
                ]
            ),
            FakeResponse(
                function_calls=[
                    FakeFunctionCall(
                        "book_appointment",
                        {
                            "date": "2030-01-15",
                            "time": "11:00",
                            "name": "Sara",
                            "party_size": 2,
                            "phone": "+251911000111",
                        },
                    )
                ]
            ),
            FakeResponse(text="I booked you for eleven."),
        ]
    )
    notes = []
    llm = VoiceLLM(client=client)
    reply = llm.answer(
        system_prompt="be brief",
        history=[],
        user_text="Book Sara for two at eleven.",
        fallback="sorry",
        language="en-US",
        on_tool_result=lambda name, result: notes.append((name, result)),
    )
    assert reply == "I booked you for eleven."
    assert appointments.store().count() == 1
    assert sender.sent[0]["to"] == "+251911000111"
    assert "11:00" in sender.sent[0]["body"]
    assert [name for name, _ in notes] == ["check_availability", "book_appointment"]
    assert "09:00" in notes[0][1]
