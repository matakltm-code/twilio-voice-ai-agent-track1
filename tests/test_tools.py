"""Tests for the business tools. Tools must never raise to the caller."""

import pytest

from src import tools
from src.tools import appointments, messaging

DAY = "2030-01-15"


class FakeSender:
    def __init__(self, error=None):
        self.sent = []
        self.error = error

    def __call__(self, to, body):
        self.sent.append({"to": to, "body": body})
        if self.error is not None:
            raise self.error


# tests/conftest.py gives every test an empty store and a silent sender.
# The booking tests below need a sender they can inspect, so they set their own.


def test_check_availability_returns_slots():
    result = tools.check_availability("2030-01-15", 2)
    assert isinstance(result, str)
    assert "2030-01-15" in result
    assert "09:00" in result


def test_check_availability_defaults_party_size():
    assert isinstance(tools.check_availability("2030-01-15"), str)


def test_bad_date_returns_a_safe_sentence():
    for bad in ["", "tomorrow", "2030-13-40", "15/01/2030", None]:
        result = tools.check_availability(bad, 2)
        assert isinstance(result, str)
        assert result.strip()
        assert "error" not in result.lower()


def test_past_date_is_refused_politely():
    result = tools.check_availability("2000-01-01", 2)
    assert isinstance(result, str)
    assert "2000-01-01" not in result or "future" in result.lower()


def test_bad_party_size_is_refused_politely():
    for size in [0, -3, 99, "many", None]:
        result = tools.check_availability("2030-01-15", size)
        assert isinstance(result, str)
        assert result.strip()
        assert "error" not in result.lower()


def test_dispatch_runs_a_known_tool():
    result = tools.dispatch("check_availability", {"date": "2030-01-15", "party_size": 2})
    assert "2030-01-15" in result


def test_dispatch_unknown_tool_returns_safe_sentence():
    result = tools.dispatch("delete_everything", {})
    assert isinstance(result, str)
    assert "error" not in result.lower()
    assert result.strip()


def test_dispatch_handles_none_args():
    assert isinstance(tools.dispatch("check_availability", None), str)


def test_booking_tools_are_registered_with_schemas():
    names = {schema["name"] for schema in tools.tool_schemas()}
    assert {"check_availability", "book_appointment", "send_sms"} <= names


def test_book_appointment_saves_the_row_and_sends_a_text():
    sender = FakeSender()
    messaging.set_sms_sender(sender)
    reply = tools.book_appointment(DAY, "11:00", "Sara", 2, "+251911000111")
    assert isinstance(reply, str)
    assert "Sara" in reply
    assert "11:00" in reply
    assert "2030-01-15" in reply
    assert appointments.store().count() == 1
    assert len(sender.sent) == 1
    assert sender.sent[0]["to"] == "+251911000111"
    assert "11:00" in sender.sent[0]["body"]


def test_a_booked_slot_is_no_longer_offered():
    tools.book_appointment(DAY, "09:00", "Sara", 2, "+251911000111")
    assert "09:00" not in tools.check_availability(DAY, 2)
    assert "11:00" in tools.check_availability(DAY, 2)


def test_a_taken_slot_cannot_be_booked_again():
    tools.book_appointment(DAY, "09:00", "Sara", 2, "+251911000111")
    reply = tools.book_appointment(DAY, "09:00", "Dawit", 1, "+251911000222")
    assert isinstance(reply, str)
    assert "Dawit" not in reply
    assert "09:00" in reply
    assert appointments.store().count() == 1


def test_a_booking_needs_a_name():
    reply = tools.book_appointment(DAY, "11:00", "  ", 2, "+251911000111")
    assert isinstance(reply, str)
    assert reply.strip()
    assert appointments.store().count() == 0


def test_a_booking_needs_a_time_we_offer():
    for bad in ["", "10:30", "noon", None]:
        reply = tools.book_appointment(DAY, bad, "Sara", 2, "+251911000111")
        assert isinstance(reply, str)
        assert reply.strip()
        assert appointments.store().count() == 0


def test_a_booking_refuses_a_past_day():
    reply = tools.book_appointment("2000-01-01", "09:00", "Sara", 2, "+251911000111")
    assert isinstance(reply, str)
    assert appointments.store().count() == 0


def test_the_text_is_english_for_an_english_call():
    sender = FakeSender()
    messaging.set_sms_sender(sender)
    tools.book_appointment(DAY, "11:00", "Sara", 2, "+251911000111")
    body = sender.sent[0]["body"]
    assert "confirmed" in body
    assert "Sara" in body
    assert "11:00" in body


def test_the_text_is_amharic_for_an_amharic_call():
    sender = FakeSender()
    messaging.set_sms_sender(sender)
    tools.book_appointment(
        DAY, "11:00", "Sara", 2, "+251911000111", language="am-ET"
    )
    body = sender.sent[0]["body"]
    assert any("\u1200" <= char <= "\u137f" for char in body)
    assert "confirmed" not in body
    assert "11:00" in body
    assert "2030-01-15" in body


def test_an_unknown_language_gets_the_english_text():
    sender = FakeSender()
    messaging.set_sms_sender(sender)
    tools.book_appointment(
        DAY, "11:00", "Sara", 2, "+251911000111", language="xx-XX"
    )
    assert "confirmed" in sender.sent[0]["body"]


def test_the_language_reaches_the_booking_through_dispatch():
    sender = FakeSender()
    messaging.set_sms_sender(sender)
    tools.dispatch(
        "book_appointment",
        {
            "date": DAY,
            "time": "11:00",
            "name": "Sara",
            "party_size": 2,
            "phone": "+251911000111",
            "language": "am-ET",
        },
    )
    assert any("\u1200" <= char <= "\u137f" for char in sender.sent[0]["body"])


def test_a_tool_without_a_language_parameter_still_runs():
    sender = FakeSender()
    messaging.set_sms_sender(sender)
    reply = tools.dispatch(
        "send_sms",
        {"phone": "+251911000111", "message": "Hello", "language": "am-ET"},
    )
    assert sender.sent == [{"to": "+251911000111", "body": "Hello"}]
    assert isinstance(reply, str)


def test_a_phone_is_optional_but_a_missing_one_is_spoken_about():
    sender = FakeSender()
    messaging.set_sms_sender(sender)
    reply = tools.book_appointment(DAY, "11:00", "Sara", 2, "")
    assert appointments.store().count() == 1
    assert sender.sent == []
    assert "number" in reply.lower()


def test_a_failed_text_does_not_lose_the_booking():
    messaging.set_sms_sender(FakeSender(error=RuntimeError("carrier down")))
    reply = tools.book_appointment(DAY, "11:00", "Sara", 2, "+251911000111")
    assert appointments.store().count() == 1
    assert "Sara" in reply
    assert "carrier down" not in reply


def test_book_appointment_is_reachable_through_dispatch():
    reply = tools.dispatch(
        "book_appointment",
        {
            "date": DAY,
            "time": "14:00",
            "name": "Sara",
            "party_size": 2,
            "phone": "+251911000111",
        },
    )
    assert "14:00" in reply
    assert appointments.store().count() == 1


def test_a_broken_store_still_speaks_a_sentence():
    class BrokenStore:
        def book(self, **kwargs):
            raise RuntimeError("disk on fire")

        def taken_times(self, day):
            raise RuntimeError("disk on fire")

        def count(self):
            return 0

    appointments.use_store(BrokenStore())
    booking = tools.dispatch(
        "book_appointment", {"date": DAY, "time": "11:00", "name": "Sara"}
    )
    availability = tools.dispatch("check_availability", {"date": DAY})
    for reply in (booking, availability):
        assert isinstance(reply, str)
        assert reply.strip()
        assert "disk on fire" not in reply
        assert "runtimeerror" not in reply.lower()


def test_tool_schemas_are_valid():
    schemas = tools.tool_schemas()
    names = {schema["name"] for schema in schemas}
    assert "check_availability" in names
    for schema in schemas:
        assert schema["description"].strip()
        assert schema["parameters"]["type"] == "object"
        assert "properties" in schema["parameters"]


def fake_schema(name):
    return {
        "name": name,
        "description": "A test tool.",
        "parameters": {"type": "object", "properties": {}},
    }


def tool_names():
    return {schema["name"] for schema in tools.tool_schemas()}


def test_new_business_tool_can_be_added_and_removed():
    tools.register_tool(fake_schema("say_hello"), lambda: "Hello there.")
    try:
        assert "say_hello" in tool_names()
        assert tools.dispatch("say_hello", {}) == "Hello there."
    finally:
        tools.unregister_tool("say_hello")
    assert "say_hello" not in tool_names()


def test_registered_tool_that_raises_gets_a_safe_sentence():
    def boom():
        raise RuntimeError("tool down")

    tools.register_tool(fake_schema("boom_tool"), boom)
    try:
        result = tools.dispatch("boom_tool", {})
    finally:
        tools.unregister_tool("boom_tool")
    assert result.strip()
    assert "traceback" not in result.lower()
    assert "runtimeerror" not in result.lower()


def test_an_async_tool_is_rejected_at_registration():
    async def async_tool(date: str = "") -> str:
        return "never spoken"

    with pytest.raises(ValueError, match="async"):
        tools.register_tool(fake_schema("async_tool"), async_tool)
    assert "async_tool" not in tool_names()


def test_a_tool_that_returns_a_coroutine_gets_a_safe_sentence():
    async def later():
        return "late answer"

    tools.register_tool(fake_schema("coroutine_tool"), lambda: later())
    try:
        result = tools.dispatch("coroutine_tool", {})
    finally:
        tools.unregister_tool("coroutine_tool")
    assert isinstance(result, str)
    assert result.strip()
    assert "coroutine" not in result.lower()
