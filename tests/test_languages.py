"""Tests for the language registry: data, matching and safe fallbacks."""

import pytest

from src import languages, twiml
from src.config import Settings
from src.languages import prompts
from src.session import SessionStore

BASE = {"PUBLIC_BASE_URL": "https://voice.example.com"}


def test_english_and_amharic_are_registered():
    codes = languages.supported_codes()
    assert "en-US" in codes
    assert "am-ET" in codes


def test_every_entry_has_all_spoken_text_and_speech_settings():
    for code in languages.supported_codes():
        item = languages.LANGUAGES[code]
        for key in (
            "label",
            "greeting",
            "fallback",
            "repeat",
            "switched",
            "sms_confirmation",
            "tts_provider",
            "voice",
            "transcription_provider",
            "speech_model",
        ):
            assert str(item.get(key, "")).strip(), f"{code} is missing {key}"


def test_amharic_entry_uses_amharic_script():
    def has_ethiopic(text):
        return any("\u1200" <= char <= "\u137f" for char in text)

    entry = languages.LANGUAGES["am-ET"]
    assert has_ethiopic(entry["greeting"])
    assert has_ethiopic(entry["fallback"])
    assert has_ethiopic(entry["switched"])


def test_unknown_language_falls_back_to_english():
    assert languages.normalise("xx-XX") == languages.DEFAULT_LANGUAGE
    assert languages.normalise(None) == languages.DEFAULT_LANGUAGE
    assert languages.entry("xx-XX")["label"] == "English"


def test_short_and_full_codes_match_a_detected_tag():
    assert languages.match_tag("am") == "am-ET"
    assert languages.match_tag("AM-et") == "am-ET"
    assert languages.match_tag("en") == "en-US"
    assert languages.match_tag("fr-FR") is None
    assert languages.match_tag("") is None


def test_caller_can_name_the_language_they_want():
    assert languages.spoken_request("Please speak Amharic") == "am-ET"
    assert languages.spoken_request("አማርኛ እባክዎ") == "am-ET"
    assert languages.spoken_request("In English please") == "en-US"


def test_keypad_digits_map_to_the_registry_order():
    assert languages.code_for_digit("1") == "en-US"
    assert languages.code_for_digit("2") == "am-ET"
    assert languages.code_for_digit("9") is None
    assert languages.code_for_digit("#") is None
    assert languages.code_for_digit("") is None
    assert languages.code_for_digit(None) is None


def test_no_language_or_ambiguous_choice_returns_none():
    assert languages.spoken_request("Do you have a table?") is None
    assert languages.spoken_request("English or Amharic?") is None
    assert languages.spoken_request("") is None


def test_a_new_language_is_data_only():
    """A third language must work through the registry, prompts and TwiML."""
    languages.LANGUAGES["fr-FR"] = {
        "label": "French",
        "greeting": "Bonjour, merci d'avoir appele {business}. Comment puis-je aider?",
        "fallback": "Desole, je ne peux pas verifier cela maintenant.",
        "repeat": "Desole, je n'ai pas entendu. Pouvez-vous repeter?",
        "switched": "Tres bien, je parle francais. Comment puis-je aider?",
        "tts_provider": "ElevenLabs",
        "voice": "21m00Tcm4TlvDq8ikWAM",
        "transcription_provider": "Deepgram",
        "speech_model": "nova-3",
    }
    languages.SPOKEN_ALIASES["french"] = "fr-FR"
    try:
        assert prompts.greeting("fr-FR", business_name="Bole Auto").startswith("Bonjour")
        assert prompts.switch_sentence("fr-FR")
        assert languages.spoken_request("Parlez French") == "fr-FR"
        assert languages.match_tag("fr") == "fr-FR"

        xml = twiml.build_twiml(Settings.from_env(BASE))
        assert 'code="fr-FR"' in xml

        store = SessionStore()
        assert store.create("CA-FR", language="fr-FR").language == "fr-FR"
    finally:
        languages.LANGUAGES.pop("fr-FR", None)
        languages.SPOKEN_ALIASES.pop("french", None)


def test_session_rejects_an_unknown_language_switch():
    session = SessionStore().create("CA1")
    with pytest.raises(ValueError):
        session.switch_language("xx-XX")
    assert session.language == "en-US"
