"""Tests for the FastAPI app: health, TwiML and the ConversationRelay socket."""

import os

import pytest
from fastapi.testclient import TestClient

from src.main import create_app
from src.config import Settings


class FakeLLM:
    def __init__(self, reply="We have nine in the morning open."):
        self.reply = reply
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
        self.calls.append({"system_prompt": system_prompt, "user_text": user_text})
        return self.reply


@pytest.fixture()
def app():
    return create_app(
        settings=Settings.from_env({"PUBLIC_BASE_URL": "https://voice.example.com"}),
        llm_factory=lambda: FakeLLM(),
    )


@pytest.fixture()
def client(app):
    with TestClient(app) as test_client:
        yield test_client


def test_default_factory_reuses_one_model_wrapper():
    app = create_app(settings=Settings.from_env({"PUBLIC_BASE_URL": "https://voice.example.com"}))
    factory = app.state.llm_factory
    assert factory() is factory()


def test_create_app_loads_a_dotenv_file_without_overriding_the_environment(
    tmp_path, monkeypatch
):
    (tmp_path / ".env").write_text(
        "BUSINESS_NAME=Dotenv Business\nGEMINI_MODEL=gemini-from-file\n", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BUSINESS_NAME", "Shell Business")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    try:
        app = create_app()
        assert app.state.settings.business_name == "Shell Business"
        assert app.state.settings.gemini_model == "gemini-from-file"
    finally:
        os.environ.pop("GEMINI_MODEL", None)


def test_the_default_model_wrapper_uses_the_configured_tool_timeout():
    app = create_app(
        settings=Settings.from_env(
            {"PUBLIC_BASE_URL": "https://voice.example.com", "TOOL_TIMEOUT_SECONDS": "2.5"}
        )
    )
    assert app.state.llm_factory().tool_timeout_seconds == 2.5


def test_the_server_settings_carry_the_host_and_port():
    settings = Settings.from_env({"PORT": "8123", "HOST": "127.0.0.1"})
    app = create_app(settings=settings, llm_factory=lambda: FakeLLM())
    assert app.state.settings.http_port == 8123
    assert app.state.settings.http_host == "127.0.0.1"


def test_ready_route_reports_a_missing_model_key(monkeypatch):
    for name in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_PHONE_NUMBER"):
        monkeypatch.delenv(name, raising=False)
    app = create_app(
        settings=Settings.from_env({"PUBLIC_BASE_URL": "https://voice.example.com"}),
        llm_factory=lambda: FakeLLM(),
    )
    with TestClient(app) as test_client:
        response = test_client.get("/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["ready"] is False
    assert [item["name"] for item in body["blocking"]] == ["gemini_key"]
    assert [item["name"] for item in body["warnings"]] == ["sms"]
    assert set(body["blocking"][0]) == {"name", "detail"}
    assert set(body["warnings"][0]) == {"name", "detail"}


def test_ready_route_is_ok_when_everything_is_set(monkeypatch):
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC-test-sid")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "test-auth-token")
    monkeypatch.setenv("TWILIO_PHONE_NUMBER", "+10000000000")
    app = create_app(
        settings=Settings.from_env(
            {
                "PUBLIC_BASE_URL": "https://voice.example.com",
                "GEMINI_API_KEY": "sk-test-secret-value",
            }
        ),
        llm_factory=lambda: FakeLLM(),
    )
    with TestClient(app) as test_client:
        response = test_client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"ready": True, "blocking": [], "warnings": []}
    assert "sk-test-secret-value" not in response.text


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_twiml_returns_xml(client):
    response = client.post("/twiml", data={"CallSid": "CA1", "From": "+100", "To": "+200"})
    assert response.status_code == 200
    assert "xml" in response.headers["content-type"]
    assert "<ConversationRelay" in response.text
    assert "wss://voice.example.com/ws" in response.text


def test_twiml_returns_500_when_url_is_missing():
    app = create_app(settings=Settings.from_env({}), llm_factory=lambda: FakeLLM())
    with TestClient(app) as test_client:
        response = test_client.post("/twiml", data={"CallSid": "CA1"})
        assert response.status_code == 500


def test_socket_setup_prompt_and_cleanup(app):
    with TestClient(app) as test_client:
        with test_client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "setup", "callSid": "CA1", "from": "+100", "to": "+200"})
            ws.send_json({"type": "prompt", "voicePrompt": "Do you have a table?"})
            data = ws.receive_json()
            assert data["type"] == "text"
            assert data["token"] == "We have nine in the morning open."
            assert data["last"] is True
            assert data["lang"] == "en-US"
            assert app.state.sessions.active_count() == 1
    assert app.state.sessions.active_count() == 0


def test_socket_prompt_without_setup_still_answers(app):
    with TestClient(app) as test_client:
        with test_client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "prompt", "voicePrompt": "hello"})
            data = ws.receive_json()
            assert data["type"] == "text"
            assert data["token"]


def test_interrupt_does_not_break_the_socket(app):
    with TestClient(app) as test_client:
        with test_client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "setup", "callSid": "CA9"})
            ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": "hello"})
            ws.send_json({"type": "prompt", "voicePrompt": "again"})
            data = ws.receive_json()
            assert data["type"] == "text"


def test_unknown_message_type_is_ignored(app):
    with TestClient(app) as test_client:
        with test_client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "dtmf", "digit": "1"})
            ws.send_json({"type": "prompt", "voicePrompt": "hi"})
            data = ws.receive_json()
            assert data["type"] == "text"


def test_empty_prompt_gets_a_short_reply(app):
    with TestClient(app) as test_client:
        with test_client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "setup", "callSid": "CA3"})
            ws.send_json({"type": "prompt", "voicePrompt": ""})
            data = ws.receive_json()
            assert data["type"] == "text"
            assert data["token"].strip()


def test_llm_failure_returns_fallback_text(app):
    app.state.llm_factory = lambda: (_ for _ in ()).throw(RuntimeError("boom"))
    with TestClient(app) as test_client:
        with test_client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "prompt", "voicePrompt": "hello"})
            data = ws.receive_json()
            assert data["type"] == "text"
            assert data["token"].strip()
