"""Tests for the TwiML builder. The public URL must never be hardcoded."""

import xml.etree.ElementTree as ET

from src import languages, twiml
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


def test_every_supported_language_has_a_language_element():
    xml = build(PUBLIC_BASE_URL="https://voice.example.com")
    relay = ET.fromstring(xml).find("./Connect/ConversationRelay")
    elements = relay.findall("./Language")
    codes = {element.get("code") for element in elements}
    assert codes == set(languages.supported_codes())
    for element in elements:
        entry = languages.entry(element.get("code"))
        assert element.get("ttsProvider") == entry["tts_provider"]
        assert element.get("voice") == entry["voice"]
        assert element.get("transcriptionProvider") == entry["transcription_provider"]
        assert element.get("speechModel") == entry["speech_model"]


def test_default_language_setting_sets_relay_language_and_greeting():
    xml = build(PUBLIC_BASE_URL="https://voice.example.com", DEFAULT_LANGUAGE="am-ET")
    relay = ET.fromstring(xml).find("./Connect/ConversationRelay")
    assert relay.get("language") == "am-ET"
    assert relay.get("welcomeGreeting") == prompts.greeting("am-ET")


def test_unknown_default_language_falls_back_to_english():
    xml = build(PUBLIC_BASE_URL="https://voice.example.com", DEFAULT_LANGUAGE="xx-XX")
    relay = ET.fromstring(xml).find("./Connect/ConversationRelay")
    assert relay.get("language") == "en-US"


def test_dtmf_detection_is_enabled_for_keypad_language_choice():
    # [TO VERIFY IN LIVE TEST / DOCS] exact attribute name and value.
    xml = build(PUBLIC_BASE_URL="https://voice.example.com")
    relay = ET.fromstring(xml).find("./Connect/ConversationRelay")
    assert relay.get("dtmfDetection") == "true"
