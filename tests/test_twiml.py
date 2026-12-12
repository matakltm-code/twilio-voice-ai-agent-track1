"""Tests for the TwiML builder. The public URL must never be hardcoded."""

import xml.etree.ElementTree as ET

from src import twiml
from src.languages import prompts
from src.config import Settings


def build(**env):
    return twiml.build_twiml(Settings.from_env(env))


def test_contains_conversation_relay():
    xml = build(PUBLIC_BASE_URL="https://voice.example.com")
    assert "<ConversationRelay" in xml
    assert "<Connect>" in xml
    assert "<Response>" in xml


def test_websocket_url_comes_from_settings():
    xml = build(PUBLIC_BASE_URL="https://voice.example.com")
    assert 'url="wss://voice.example.com/ws"' in xml


def test_url_is_not_hardcoded_ngrok():
    xml = build(TWILIO_APP_HOST="some-other-host.example.com")
    assert "wss://some-other-host.example.com/ws" in xml
    assert "ngrok" not in xml


def test_https_in_url_becomes_wss_with_path():
    xml = build(PUBLIC_BASE_URL="https://voice.example.com/voice/")
    assert 'url="wss://voice.example.com/voice/ws"' in xml


def test_language_and_greeting_are_valid_and_escaped():
    xml = build(PUBLIC_BASE_URL="https://voice.example.com")
    root = ET.fromstring(xml)
    relay = root.find("./Connect/ConversationRelay")
    assert relay is not None
    assert relay.get("language") == "en-US"
    assert relay.get("welcomeGreeting") == prompts.greeting("en-US")


def test_special_characters_are_escaped():
    settings = Settings.from_env(
        {"PUBLIC_BASE_URL": "https://voice.example.com", "BUSINESS_NAME": "Ali & Sons"}
    )
    xml = twiml.build_twiml(settings)
    assert "&amp;" in xml
    ET.fromstring(xml)  # must still be valid XML


def test_missing_base_url_raises_value_error():
    import pytest

    with pytest.raises(ValueError):
        build()


def test_providers_are_named():
    xml = build(PUBLIC_BASE_URL="https://voice.example.com")
    relay = ET.fromstring(xml).find("./Connect/ConversationRelay")
    assert relay.get("ttsProvider") in {"ElevenLabs", "Google", "Amazon"}
    assert relay.get("transcriptionProvider") in {"Deepgram", "Google"}
    assert relay.get("voice")
