"""Tests for the friendly status page and its JSON twin.

The page and the JSON copy must never show a secret value.
"""

from fastapi.testclient import TestClient

from src.config import Settings
from src.main import create_app
from src.status_page import render, summary

READY_ENV = {
    "PUBLIC_BASE_URL": "https://voice.example.com",
    "GEMINI_API_KEY": "sk-test-secret-value",
}
SMS_ENV = {
    "TWILIO_ACCOUNT_SID": "AC-test-sid",
    "TWILIO_AUTH_TOKEN": "test-auth-token",
    "TWILIO_PHONE_NUMBER": "+10000000000",
}


class FakeLLM:
    def answer(self, **kwargs):
        return "Hello."


def make_app(env=None):
    return create_app(
        settings=Settings.from_env(READY_ENV if env is None else env),
        llm_factory=lambda: FakeLLM(),
    )


def test_the_summary_names_the_running_agent():
    data = summary(Settings.from_env(READY_ENV), env=SMS_ENV)
    assert data["status"] == "ready"
    assert data["ready"] is True
    assert data["business"] == "Habesha Services"
    assert data["model"] == "gemini-2.5-flash"
    assert data["voice_socket"] == "wss://voice.example.com/ws"
    assert data["webhook_url"] == "https://voice.example.com/twiml"


def test_the_summary_reports_a_missing_configuration_as_not_ready():
    data = summary(Settings.from_env({}), env={})
    assert data["status"] == "not ready"
    assert data["ready"] is False
    assert [item["name"] for item in data["blocking"]] == ["public_url", "gemini_key"]
    assert data["voice_socket"] == ""
    assert data["webhook_url"] == ""


def test_the_summary_carries_the_live_counters():
    data = summary(Settings.from_env(READY_ENV), active_calls=2, uptime_seconds=61.0, env=SMS_ENV)
    assert data["active_calls"] == 2
    assert data["uptime_seconds"] == 61.0


def test_the_page_is_html_with_the_key_facts():
    page = render(Settings.from_env(READY_ENV), env=SMS_ENV)
    assert page.lstrip().startswith("<!DOCTYPE html>")
    assert "Habesha Services" in page
    assert "gemini-2.5-flash" in page
    assert "wss://voice.example.com/ws" in page
    assert "https://voice.example.com/twiml" in page
    assert "Agent is running" in page
    assert 'http-equiv="refresh"' in page


def test_the_page_shows_a_degraded_state_and_the_blocker():
    page = render(Settings.from_env({}), env={})
    assert "Agent is running, but not ready" in page
    assert "PUBLIC_BASE_URL" in page
    assert "GEMINI_API_KEY" in page


def test_the_page_shows_the_live_counters():
    page = render(Settings.from_env(READY_ENV), active_calls=3, uptime_seconds=125.0, env=SMS_ENV)
    assert ">3<" in page.replace(" ", "")
    assert "2m 5s" in page


def test_the_page_escapes_the_business_name():
    settings = Settings.from_env(
        {"PUBLIC_BASE_URL": "https://voice.example.com", "BUSINESS_NAME": "<b>Shop</b>"}
    )
    page = render(settings, env={})
    assert "&lt;b&gt;Shop&lt;/b&gt;" in page
    assert "<b>Shop</b>" not in page


def test_the_page_never_shows_a_secret_value():
    page = render(Settings.from_env(READY_ENV), env=SMS_ENV)
    data = str(summary(Settings.from_env(READY_ENV), env=SMS_ENV))
    for secret in ("sk-test-secret-value", "AC-test-sid", "test-auth-token"):
        assert secret not in page
        assert secret not in data


def test_the_root_route_returns_the_page():
    with TestClient(make_app()) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Agent is running" in response.text


def test_the_root_route_works_when_configured_with_nothing():
    with TestClient(make_app({})) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert "not ready" in response.text


def test_the_root_route_counts_an_open_call():
    app = make_app()
    with TestClient(app) as client:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "setup", "callSid": "CA1"})
            page = client.get("/").text
    assert ">1<" in page.replace(" ", "")


def test_the_json_route_returns_the_same_facts():
    with TestClient(make_app()) as client:
        response = client.get("/status.json")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["voice_socket"] == "wss://voice.example.com/ws"
    assert body["webhook_url"] == "https://voice.example.com/twiml"
    assert body["active_calls"] == 0
    assert "sk-test-secret-value" not in response.text
