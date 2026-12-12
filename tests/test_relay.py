"""Tests for the ConversationRelay message loop, driven by a fake socket."""

import asyncio
import threading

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
    socket, _ = run([{"type": "mark", "name": "x"}, {"type": "prompt", "voicePrompt": "hi"}])
    assert len(socket.sent) == 1


def test_dtmf_digit_switches_language_and_confirms_it():
    sessions = SessionStore()
    socket, _ = run(
        [{"type": "setup", "callSid": "CA1"}, {"type": "dtmf", "digit": "2"}],
        sessions=sessions,
    )
    # Twilio sends dtmf messages as JSON over the same socket.
    # [TO VERIFY IN LIVE TEST / DOCS] exact digit message type and field name.
    assert socket.sent[0] == {
        "type": "switchLanguage",
        "language": "am-ET",
        "ttsLanguage": "am-ET",
        "transcriptionLanguage": "am-ET",
    }
    assert socket.sent[-1] == {
        "type": "text",
        "token": prompts.switch_sentence("am-ET"),
        "last": True,
        "lang": "am-ET",
    }


def test_dtmf_digit_already_in_use_only_confirms():
    sessions = SessionStore()
    socket, _ = run(
        [{"type": "setup", "callSid": "CA1"}, {"type": "dtmf", "digit": "1"}],
        sessions=sessions,
    )
    assert [item["type"] for item in socket.sent] == ["text"]
    assert socket.sent[0]["token"] == prompts.switch_sentence("en-US")


def test_dtmf_digit_outside_the_registry_is_ignored():
    socket, _ = run([{"type": "setup", "callSid": "CA1"}, {"type": "dtmf", "digit": "9"}])
    assert socket.sent == []


class QueueSocket:
    """A socket whose messages arrive when the test puts them in the queue."""

    def __init__(self):
        self.inbox = asyncio.Queue()
        self.accepted = False
        self.sent = []

    async def accept(self):
        self.accepted = True

    async def receive_json(self):
        item = await self.inbox.get()
        if isinstance(item, Exception):
            raise item
        return item

    async def send_json(self, payload):
        self.sent.append(payload)


def test_interrupt_drops_the_answer_that_is_still_being_written():
    """The caller speaks over the agent: the pending answer must not be spoken."""

    async def scenario():
        socket = QueueSocket()
        started = threading.Event()
        release = threading.Event()

        def responder(*, settings, session, user_text, llm_factory):
            started.set()
            release.wait(2)
            return "a long answer the caller no longer wants"

        task = asyncio.create_task(
            relay.serve(
                socket,
                sessions=SessionStore(),
                settings=SETTINGS,
                llm_factory=lambda: None,
                responder=responder,
            )
        )
        await socket.inbox.put({"type": "setup", "callSid": "CA1"})
        await socket.inbox.put({"type": "prompt", "voicePrompt": "hello"})
        while not started.is_set():
            await asyncio.sleep(0.01)
        await socket.inbox.put({"type": "interrupt", "utteranceUntilInterrupt": "stop"})
        await asyncio.sleep(0.1)
        release.set()
        await asyncio.sleep(0.1)
        await socket.inbox.put(WebSocketDisconnect(code=1000))
        await asyncio.wait_for(task, timeout=3)
        return socket

    socket = asyncio.run(scenario())
    assert socket.sent == []


def test_a_turn_after_an_interrupt_is_still_answered():
    socket, _ = run(
        [
            {"type": "setup", "callSid": "CA1"},
            {"type": "prompt", "voicePrompt": "one"},
            {"type": "interrupt"},
            {"type": "prompt", "voicePrompt": "two"},
        ]
    )
    # "one" was replaced by the caller; the next turn must still be spoken.
    assert all(item["type"] == "text" for item in socket.sent)
    assert socket.sent[-1]["token"] == "reply to two"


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


def test_stale_sessions_are_swept_when_a_new_call_starts():
    sessions = SessionStore()
    old = sessions.create("CA-OLD")
    old.last_active -= 10_000
    run([{"type": "setup", "callSid": "CA1"}], sessions=sessions)
    assert sessions.get("CA-OLD") is None


def test_socket_error_is_contained_and_sessions_are_cleared():
    sessions = SessionStore()
    socket, _ = run(
        [{"type": "setup", "callSid": "CA1"}, RuntimeError("socket broke")],
        sessions=sessions,
    )
    assert sessions.active_count() == 0
    assert socket.sent == []
