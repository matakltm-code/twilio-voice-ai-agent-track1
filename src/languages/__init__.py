"""Language registry. Language is data: add an entry, not code.

Adding a language means one entry here, one greeting and fallback sentence in
`src/languages/prompts.py`, and one spoken-name alias. The call flow in
`src/main.py`, `src/relay.py` and `src/conversation.py` stays the same.

Provider pairs, voices and speech models are passed to Twilio through the
`<ConversationRelay>` element. Amharic values are unconfirmed until a live call
proves them, so they carry the verification tag.
"""

from __future__ import annotations

DEFAULT_LANGUAGE = "en-US"

# [TO VERIFY IN LIVE TEST / DOCS] provider pair and voice per language.
LANGUAGES: dict[str, dict[str, str]] = {
    "en-US": {
        "label": "English",
        "greeting": "Hello, thank you for calling {business}. How can I help you?",
        "fallback": "Sorry, I could not check that just now. Please leave your number and we will call you back.",
        "repeat": "Sorry, I did not hear you. Could you say that again?",
        "tts_provider": "ElevenLabs",
        "voice": "21m00Tcm4TlvDq8ikWAM",  # [TO VERIFY IN LIVE TEST / DOCS] ElevenLabs voice
        "transcription_provider": "Deepgram",
        "speech_model": "nova-3",  # [TO VERIFY IN LIVE TEST / DOCS] STT model name
    },
    "am-ET": {
        "label": "Amharic",
        "greeting": "ሰላም፣ እንኳን ወደ {business} በደህና መጡ። እንዴት ልርዳዎት?",
        "fallback": "ይቅርታ፣ አሁን መረጃውን ማግኘት አልቻልኩም። ስልክ ቁጥርዎን ቢተዉ እንደገና እንደውላለን።",
        "repeat": "ይቅርታ፣ በደንብ አልሰማሁም። እባክዎ ደግመው ይናገሩ?",
        "tts_provider": "ElevenLabs",
        "voice": "21m00Tcm4TlvDq8ikWAM",  # [TO VERIFY IN LIVE TEST / DOCS] Amharic voice
        "transcription_provider": "Deepgram",
        "speech_model": "nova-3",  # [TO VERIFY IN LIVE TEST / DOCS] Amharic STT
    },
}

# Spoken names a caller may say to choose a language.
SPOKEN_ALIASES: dict[str, str] = {
    "english": "en-US",
    "amharic": "am-ET",
    "አማርኛ": "am-ET",
}


def supported_codes() -> list[str]:
    return list(LANGUAGES)


def is_supported(code: str) -> bool:
    return code in LANGUAGES


def entry(code: str) -> dict[str, str]:
    """Return the registry entry, or the default one for an unknown code."""
    return LANGUAGES.get(code, LANGUAGES[DEFAULT_LANGUAGE])


def normalise(code: str | None) -> str:
    """Map a caller or Twilio tag to a registry code, else the default."""
    raw = (code or "").strip()
    if not raw:
        return DEFAULT_LANGUAGE
    if raw in LANGUAGES:
        return raw
    lower = raw.lower()
    if lower in LANGUAGES:
        return lower
    if lower in SPOKEN_ALIASES:
        return SPOKEN_ALIASES[lower]
    short = lower.split("-")[0]
    for candidate in LANGUAGES:
        if candidate.lower().split("-")[0] == short:
            return candidate
    return DEFAULT_LANGUAGE
