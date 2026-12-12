"""Tests for the SMS tool. It must speak a sentence and never raise."""

import pytest

from src.tools import messaging


class FakeSender:
    def __init__(self, error=None):
        self.sent = []
        self.error = error

    def __call__(self, to, body):
        self.sent.append({"to": to, "body": body})
        if self.error is not None:
            raise self.error


@pytest.fixture(autouse=True)
def reset_sender():
    messaging.set_sms_sender(None)
    yield
    messaging.set_sms_sender(None)


def test_a_good_number_gets_the_text():
    sender = FakeSender()
    messaging.set_sms_sender(sender)
    reply = messaging.send_sms("+251911000111", "Your booking is confirmed.")
    assert sender.sent == [{"to": "+251911000111", "body": "Your booking is confirmed."}]
    assert isinstance(reply, str)
    assert "text" in reply.lower()


def test_a_missing_number_asks_for_one_and_sends_nothing():
    sender = FakeSender()
    messaging.set_sms_sender(sender)
    for bad in ["", "   ", None, "hello", "12345"]:
        reply = messaging.send_sms(bad, "Your booking is confirmed.")
        assert isinstance(reply, str)
        assert reply.strip()
        assert "error" not in reply.lower()
    assert sender.sent == []


def test_an_empty_message_asks_what_to_say():
    sender = FakeSender()
    messaging.set_sms_sender(sender)
    reply = messaging.send_sms("+251911000111", "   ")
    assert isinstance(reply, str)
    assert reply.strip()
    assert sender.sent == []


def test_no_provider_gives_a_sentence_not_a_crash():
    messaging.set_sms_sender(None)
    messaging.reset_default_sender()
    reply = messaging.send_sms("+251911000111", "Your booking is confirmed.")
    assert isinstance(reply, str)
    assert reply.strip()
    assert "error" not in reply.lower()
    assert "traceback" not in reply.lower()


def test_a_failing_provider_gives_a_sentence_not_a_crash():
    messaging.set_sms_sender(FakeSender(error=RuntimeError("carrier down")))
    reply = messaging.send_sms("+251911000111", "Your booking is confirmed.")
    assert isinstance(reply, str)
    assert reply.strip()
    assert "carrier down" not in reply
    assert "runtimeerror" not in reply.lower()


def test_phone_numbers_are_cleaned_before_sending():
    sender = FakeSender()
    messaging.set_sms_sender(sender)
    messaging.send_sms(" +251 911 000 111 ", "Hello")
    assert sender.sent[0]["to"] == "+251911000111"


def test_the_schema_describes_the_tool():
    schema = messaging.SCHEMA
    assert schema["name"] == "send_sms"
    assert schema["description"].strip()
    assert set(schema["parameters"]["required"]) == {"phone", "message"}
