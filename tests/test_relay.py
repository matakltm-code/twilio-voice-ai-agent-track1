"""Tests for the ConversationRelay message loop, driven by a fake socket."""

import asyncio

from starlette.websockets import WebSocketDisconnect

from src import relay
from src.config import Settings
from src.languages import prompts
from src.session import SessionStore

SETTINGS = Settings.from_env({"PUBLIC_BASE_URL": "https://voice.example.com"})


class FakeSocket:
    """Looks like the small part of WebSocket that the loop uses."""

    def __init__(self, messages):
        self.messages = list(messages)
        self.accepted = False
        self.sent = []

    async def accept(self):
        self.accepted = True

    async def receive_json(self):
        if not self.messages:
            raise WebSocketDisconnect(code=1000)
        item = self.messages.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    async def send_json(self, payload):
        self.sent.append(payload)


def run(messages, responder=None, sessions=None):
    socket = FakeSocket(messages)
    # An empty SessionStore is falsy because of __len__, so compare with None.
    if sessions is None:
        sessions = SessionStore()

    def default_responder(*, settings, session, user_text, llm_factory):
        return f"reply to {user_text}"

    asyncio.run(
        relay.serve(
            socket,
            sessions=sessions,
            settings=SETTINGS,
            llm_factory=lambda: None,
            responder=responder or default_responder,
        )
    )
    return socket, sessions


def test_socket_is_accepted_and_closed_by_disconnect():
    socket, _ = run([])
    assert socket.accepted is True
    assert socket.sent == []


def test_setup_creates_a_session_that_is_removed_after_the_call():
    seen = {}

    def responder(*, settings, session, user_text, llm_factory):
        seen["active"] = sessions.active_count()
        return "ok"

    sessions = SessionStore()
    run(
        [
            {"type": "setup", "callSid": "CA1"},
            {"type": "prompt", "voicePrompt": "hello"},
        ],
        responder=responder,
        sessions=sessions,
    )
    assert seen["active"] == 1
    assert sessions.active_count() == 0


def test_prompt_sends_one_final_text_reply_in_the_session_language():
    socket, _ = run(
        [
            {"type": "setup", "callSid": "CA1"},
            {"type": "prompt", "voicePrompt": "Do you have a table?"},
        ]
    )
    assert socket.sent == [
        {"type": "text", "token": "reply to Do you have a table?", "last": True, "lang": "en-US"}
    ]


def test_setup_language_is_used_for_the_reply_tag():
    sessions = SessionStore()
    sessions.create("CA5", language="am-ET")
    socket, _ = run(
        [{"type": "setup", "callSid": "CA5"}, {"type": "prompt", "voicePrompt": "ሰላም"}],
        sessions=sessions,
    )
    assert socket.sent[0]["lang"] == "am-ET"


def test_interrupt_does_not_stop_later_turns():
    socket, _ = run(
        [
            {"type": "setup", "callSid": "CA1"},
            {"type": "interrupt", "utteranceUntilInterrupt": "hello"},
            {"type": "prompt", "voicePrompt": "again"},
        ]
    )
    assert len(socket.sent) == 1
    assert socket.sent[0]["token"] == "reply to again"


def test_unknown_message_types_are_ignored():
    socket, _ = run([{"type": "dtmf", "digit": "1"}, {"type": "prompt", "voicePrompt": "hi"}])
    assert len(socket.sent) == 1


def test_caller_named_language_switches_and_answers_in_it():
    sessions = SessionStore()
    called = []

    def responder(*, settings, session, user_text, llm_factory):
        called.append(session.language)
        return "model answer"

    socket, _ = run(
        [
            {"type": "setup", "callSid": "CA1"},
            {"type": "prompt", "voicePrompt": "Amharic please"},
        ],
        responder=responder,
        sessions=sessions,
    )
    assert called == []
    assert socket.sent[0]["type"] == "switchLanguage"
    assert socket.sent[0]["language"] == "am-ET"
    assert socket.sent[-1] == {
        "type": "text",
        "token": prompts.switch_sentence("am-ET"),
        "last": True,
        "lang": "am-ET",
    }


def test_detected_language_tag_switches_after_two_turns():
    sessions = SessionStore()
    socket, _ = run(
        [
            {"type": "setup", "callSid": "CA1"},
            {"type": "prompt", "voicePrompt": "ሰላም", "lang": "am"},
            {"type": "prompt", "voicePrompt": "እንዴት ነህ", "lang": "am"},
            {"type": "prompt", "voicePrompt": "ደህና ነኝ", "lang": "am"},
        ],
        sessions=sessions,
    )
    assert [item["type"] for item in socket.sent].count("switchLanguage") == 1
    assert [item for item in socket.sent if item["type"] == "text"][-1]["lang"] == "am-ET"


def test_unsupported_language_tag_keeps_english_and_names_the_languages():
    sessions = SessionStore()
    socket, _ = run(
        [
            {"type": "setup", "callSid": "CA1"},
            {"type": "prompt", "voicePrompt": "Bonjour", "lang": "fr-FR"},
        ],
        sessions=sessions,
    )
    assert socket.sent == [
        {
            "type": "text",
            "token": prompts.unsupported_sentence(),
            "last": True,
            "lang": "en-US",
        }
    ]
    assert sessions.active_count() == 0


def test_socket_error_is_contained_and_sessions_are_cleared():
    sessions = SessionStore()
    socket, _ = run(
        [{"type": "setup", "callSid": "CA1"}, RuntimeError("socket broke")],
        sessions=sessions,
    )
    assert sessions.active_count() == 0
    assert socket.sent == []
