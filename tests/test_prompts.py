"""Tests for the voice prompt rules."""

from src.languages import prompts


def test_system_prompt_names_the_language():
    text = prompts.build_system_prompt("en-US")
    assert "English" in text
    assert "en-US" in text


def test_system_prompt_has_voice_rules():
    text = prompts.build_system_prompt("en-US").lower()
    assert "short" in text
    assert "number" in text
    assert "markdown" in text
    assert "never invent" in text or "do not invent" in text


def test_system_prompt_includes_business_name():
    text = prompts.build_system_prompt("en-US", business_name="Bole Auto")
    assert "Bole Auto" in text


def test_unknown_language_falls_back_to_english_prompt():
    text = prompts.build_system_prompt("xx-XX")
    assert "English" in text


def test_greeting_is_non_empty_for_every_language():
    for code in prompts.supported_languages():
        assert prompts.greeting(code).strip()


def test_greeting_mentions_the_business_name():
    assert "Bole Auto" in prompts.greeting("en-US", business_name="Bole Auto")


def test_fallback_sentence_is_non_empty():
    for code in prompts.supported_languages():
        assert prompts.fallback_sentence(code).strip()


def test_callback_offer_is_short():
    text = prompts.fallback_sentence("en-US")
    assert len(text) < 240
