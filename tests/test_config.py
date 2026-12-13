"""Tests for settings loading and the public URL rules."""

import os

import pytest

from src import config
from src.config import Settings


def test_public_base_url_wins_over_app_host():
    settings = Settings.from_env(
        {
            "PUBLIC_BASE_URL": "https://voice.example.com",
            "TWILIO_APP_HOST": "old.example.com",
        }
    )
    assert settings.public_base_url == "https://voice.example.com"


def test_app_host_is_used_when_public_url_is_missing():
    settings = Settings.from_env({"TWILIO_APP_HOST": "abc.ngrok.app"})
    assert settings.public_base_url == "https://abc.ngrok.app"
    assert settings.ws_url() == "wss://abc.ngrok.app/ws"


def test_public_url_without_scheme_gets_https():
    settings = Settings.from_env({"PUBLIC_BASE_URL": "voice.example.com"})
    assert settings.ws_url() == "wss://voice.example.com/ws"


def test_missing_base_url_raises_value_error():
    settings = Settings.from_env({})
    with pytest.raises(ValueError, match="PUBLIC_BASE_URL"):
        settings.ws_url()


def test_empty_base_url_raises_value_error():
    settings = Settings.from_env({"PUBLIC_BASE_URL": "   "})
    with pytest.raises(ValueError):
        settings.ws_url()


def test_ws_url_keeps_path_and_drops_trailing_slash():
    settings = Settings.from_env({"PUBLIC_BASE_URL": "https://x.example.com/voice/"})
    assert settings.ws_url() == "wss://x.example.com/voice/ws"


def test_http_becomes_ws():
    settings = Settings.from_env({"PUBLIC_BASE_URL": "http://127.0.0.1:8000"})
    assert settings.ws_url() == "ws://127.0.0.1:8000/ws"


def test_defaults_are_sane():
    settings = Settings.from_env({})
    assert settings.default_language == "en-US"
    assert settings.llm_timeout_seconds > 0
    assert settings.business_name
    assert settings.gemini_model


def test_timeout_can_be_set_from_env():
    settings = Settings.from_env({"LLM_TIMEOUT_SECONDS": "3.5"})
    assert settings.llm_timeout_seconds == 3.5


def test_session_max_age_can_be_set_from_env():
    settings = Settings.from_env({"SESSION_MAX_AGE_SECONDS": "90"})
    assert settings.session_max_age_seconds == 90.0


def test_bad_session_max_age_falls_back_to_default():
    settings = Settings.from_env({"SESSION_MAX_AGE_SECONDS": "soon"})
    assert settings.session_max_age_seconds == Settings().session_max_age_seconds


def test_bad_timeout_falls_back_to_default():
    settings = Settings.from_env({"LLM_TIMEOUT_SECONDS": "not-a-number"})
    assert settings.llm_timeout_seconds == Settings().llm_timeout_seconds


def test_port_can_be_set_from_env():
    settings = Settings.from_env({"PORT": "8080"})
    assert settings.http_port == 8080


def test_default_port_is_8000():
    assert Settings.from_env({}).http_port == 8000


def test_bad_or_out_of_range_port_falls_back_to_default():
    for bad in ["", "http", "0", "70000", "-1"]:
        assert Settings.from_env({"PORT": bad}).http_port == 8000


def test_host_can_be_set_from_env():
    assert Settings.from_env({"HOST": "127.0.0.1"}).http_host == "127.0.0.1"
    assert Settings.from_env({}).http_host == "0.0.0.0"


def test_tool_timeout_can_be_set_from_env():
    settings = Settings.from_env({"TOOL_TIMEOUT_SECONDS": "2.5"})
    assert settings.tool_timeout_seconds == 2.5


def test_bad_tool_timeout_falls_back_to_default():
    settings = Settings.from_env({"TOOL_TIMEOUT_SECONDS": "slow"})
    assert settings.tool_timeout_seconds == Settings().tool_timeout_seconds


def test_load_env_reads_the_file_without_overriding_the_environment(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "GEMINI_API_KEY=from-file\nBUSINESS_NAME=File Business\n", encoding="utf-8"
    )
    monkeypatch.setenv("GEMINI_API_KEY", "from-shell")
    monkeypatch.delenv("BUSINESS_NAME", raising=False)

    assert config.load_env(env_file) is True
    assert os.environ["GEMINI_API_KEY"] == "from-shell"
    assert Settings.from_env().business_name == "File Business"


def test_load_env_returns_false_for_a_missing_file(tmp_path):
    assert config.load_env(tmp_path / "missing.env") is False


def test_explicit_mapping_wins_over_a_loaded_file(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("BUSINESS_NAME=File Business\n", encoding="utf-8")
    monkeypatch.setenv("BUSINESS_NAME", "Shell Business")

    assert config.load_env(env_file) is True
    assert Settings.from_env().business_name == "Shell Business"
    assert Settings.from_env({"BUSINESS_NAME": "Explicit"}).business_name == "Explicit"
