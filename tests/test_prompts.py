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


def test_amharic_prompt_asks_for_amharic_only():
    text = prompts.build_system_prompt("am-ET")
    assert "Amharic" in text
    assert "am-ET" in text
    assert "Answer only in Amharic" in text


def test_switch_sentence_exists_for_every_language():
    for code in prompts.supported_languages():
        assert prompts.switch_sentence(code).strip()


def test_switch_sentence_is_in_the_new_language():
    text = prompts.switch_sentence("am-ET")
    assert any("\u1200" <= char <= "\u137f" for char in text)


def test_unsupported_language_reply_names_both_languages():
    text = prompts.unsupported_sentence()
    assert "English" in text
    assert "Amharic" in text
    assert len(text) < 240
