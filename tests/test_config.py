"""Tests for settings loading and the public URL rules."""

import pytest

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
