"""Tests for the pre-flight readiness report. It must never echo a secret."""

from src.config import Settings
from src.readiness import report

SMS_ENV = {
    "TWILIO_ACCOUNT_SID": "AC-test-sid",
    "TWILIO_AUTH_TOKEN": "test-auth-token",
    "TWILIO_PHONE_NUMBER": "+10000000000",
}


def ready_settings():
    return Settings.from_env(
        {
            "PUBLIC_BASE_URL": "https://voice.example.com",
            "GEMINI_API_KEY": "sk-test-secret-value",
        }
    )


def test_a_fully_configured_server_is_ready():
    result = report(ready_settings(), env=SMS_ENV)
    assert result["ready"] is True
    assert result["blocking"] == []
    assert result["warnings"] == []


def test_a_missing_public_url_blocks_the_call():
    settings = Settings.from_env({"GEMINI_API_KEY": "sk-test-secret-value"})
    result = report(settings, env=SMS_ENV)
    assert result["ready"] is False
    assert [item["name"] for item in result["blocking"]] == ["public_url"]
    assert "PUBLIC_BASE_URL" in result["blocking"][0]["detail"]


def test_a_missing_gemini_key_blocks_the_call():
    settings = Settings.from_env({"PUBLIC_BASE_URL": "https://voice.example.com"})
    result = report(settings, env=SMS_ENV)
    assert result["ready"] is False
    assert [item["name"] for item in result["blocking"]] == ["gemini_key"]
    assert "GEMINI_API_KEY" in result["blocking"][0]["detail"]


def test_a_bad_public_url_blocks_the_call():
    settings = Settings.from_env(
        {"PUBLIC_BASE_URL": "ftp://voice.example.com", "GEMINI_API_KEY": "k"}
    )
    result = report(settings, env=SMS_ENV)
    assert result["ready"] is False
    assert "public_url" in [item["name"] for item in result["blocking"]]


def test_missing_sms_settings_only_warns():
    result = report(ready_settings(), env={})
    assert result["ready"] is True
    assert result["blocking"] == []
    assert [item["name"] for item in result["warnings"]] == ["sms"]
    assert "TWILIO_ACCOUNT_SID" in result["warnings"][0]["detail"]


def test_a_partial_sms_setup_still_warns():
    env = {"TWILIO_ACCOUNT_SID": "AC-test-sid", "TWILIO_AUTH_TOKEN": "test-auth-token"}
    result = report(ready_settings(), env=env)
    assert [item["name"] for item in result["warnings"]] == ["sms"]
    assert "TWILIO_PHONE_NUMBER" in result["warnings"][0]["detail"]


def test_the_report_never_contains_a_secret_value():
    settings = Settings.from_env(
        {"PUBLIC_BASE_URL": "https://voice.example.com", "GEMINI_API_KEY": "sk-test-secret-value"}
    )
    text = str(report(settings, env=SMS_ENV))
    assert "sk-test-secret-value" not in text
    assert "test-auth-token" not in text
    assert "AC-test-sid" not in text


def test_an_empty_environment_reports_two_blockers():
    result = report(Settings.from_env({}), env={})
    assert result["ready"] is False
    assert [item["name"] for item in result["blocking"]] == ["public_url", "gemini_key"]


def test_an_item_has_only_a_name_and_a_detail():
    result = report(Settings.from_env({}), env={})
    for item in result["blocking"] + result["warnings"]:
        assert set(item) == {"name", "detail"}
        assert item["name"]
        assert item["detail"]


def test_a_blocker_does_not_carry_a_hardcoded_ok_field():
    settings = Settings.from_env({"GEMINI_API_KEY": "sk-test-secret-value"})
    result = report(settings, env={})
    assert "ok" not in result["blocking"][0]
    assert "ok" not in result["warnings"][0]
