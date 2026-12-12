"""Language registry. Language is data: add an entry, not code.

Adding a language means one entry here, one greeting and fallback sentence in
`src/languages/prompts.py`, and one spoken-name alias. The call flow in
`src/main.py`, `src/relay.py` and `src/conversation.py` stays the same.

Provider pairs, voices and speech models are passed to Twilio through the
`<ConversationRelay>` element. Amharic values are unconfirmed until a live call
proves them, so they carry the verification tag.
"""

from __future__ import annotations

import re

DEFAULT_LANGUAGE = "en-US"
_ETHIOPIC = re.compile(r"[\u1200-\u137f]+")
_WORDS = re.compile(r"[a-z]+")

# [TO VERIFY IN LIVE TEST / DOCS] provider pair and voice per language.
LANGUAGES: dict[str, dict[str, str]] = {
    "en-US": {
        "label": "English",
        "greeting": "Hello, thank you for calling {business}. How can I help you?",
        "fallback": "Sorry, I could not check that just now. Please leave your number and we will call you back.",
        "repeat": "Sorry, I did not hear you. Could you say that again?",
        "switched": "Okay, I will speak English. How can I help you?",
        "sms_confirmation": (
            "Your booking for {party_size} on {day} at {time} is confirmed, "
            "{name}. Reference {reference}. Thank you for calling."
        ),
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
        "switched": "እሺ፣ አሁን በአማርኛ እናገራለሁ። እንዴት ልርዳዎት?",
        # Amharic wording: ask a native speaker to check it before the demo.
        "sms_confirmation": (
            "ቦታዎ ተይዟል። {name}፣ {party_size} ሰው፣ {day} ቀን {time} ሰዓት። "
            "የማጣቀሻ ቁጥር {reference}። ስለጠሩን እናመሰግናለን።"
        ),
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


def match_tag(tag: str | None) -> str | None:
    """Strictly map a Twilio or BCP-47 tag to a registry code. No fallback.

    Use this for STT tags: a tag we do not know must not silently become
    English. Use `normalise` where a default is wanted.
    """
    raw = (tag or "").strip()
    if not raw:
        return None
    if raw in LANGUAGES:
        return raw
    lower = raw.lower()
    for candidate in LANGUAGES:
        if candidate.lower() == lower:
            return candidate
    short = lower.split("-")[0]
    for candidate in LANGUAGES:
        if candidate.lower().split("-")[0] == short:
            return candidate
    return None


def code_for_digit(digit: str | None) -> str | None:
    """Map a keypad digit to a registry language. `1` is the first entry.

    A caller with no words to say, or a noisy line, can press a key instead.
    An unknown digit returns None so the call flow stays silent about it.
    """
    raw = (digit or "").strip()
    if not raw.isdigit():
        return None
    codes = supported_codes()
    index = int(raw) - 1
    return codes[index] if 0 <= index < len(codes) else None


def spoken_request(text: str | None) -> str | None:
    """The language a caller asks for by name, if they name exactly one."""
    raw = (text or "").strip()
    if not raw:
        return None
    found: set[str] = set()
    for alias, code in SPOKEN_ALIASES.items():
        if _ETHIOPIC.search(alias):
            if alias in raw:
                found.add(code)
        elif alias in _WORDS.findall(raw.lower()):
            found.add(code)
    return found.pop() if len(found) == 1 else None


def normalise(code: str | None) -> str:
    """Map a caller or Twilio tag to a registry code, else the default."""
    resolved = match_tag(code)
    if resolved is not None:
        return resolved
    raw = (code or "").strip().lower()
    if raw in SPOKEN_ALIASES:
        return SPOKEN_ALIASES[raw]
    return DEFAULT_LANGUAGE
