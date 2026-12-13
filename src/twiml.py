"""The TwiML that connects a call to ConversationRelay."""

from __future__ import annotations

from xml.sax.saxutils import quoteattr

from src import languages
from src.config import Settings
from src.languages import prompts


def build_twiml(settings: Settings | None = None) -> str:
    """Return the TwiML for an inbound call.

    The WebSocket URL comes from settings, so the same code runs on ngrok, a
    tunnel or Cloud Run without edits. Raises ValueError when no base URL is
    configured; the caller must turn that into a clear server error.
    """
    settings = settings or Settings.from_env()
    url = settings.ws_url()

    code = languages.normalise(settings.default_language)
    entry = languages.entry(code)
    greeting = prompts.greeting(code, settings.business_name)

    attributes = {
        "url": url,
        "welcomeGreeting": greeting,
        "welcomeGreetingInterruptible": "any",
        # [TO VERIFY IN LIVE TEST / DOCS] exact attribute name and value that
        # turn keypad digits into the `dtmf` messages read by src/relay.py.
        "dtmfDetection": "true",
        "language": code,
        "ttsProvider": entry["tts_provider"],
        "voice": entry["voice"],
        "transcriptionProvider": entry["transcription_provider"],
    }
    rendered = " ".join(f"{name}={quoteattr(value)}" for name, value in attributes.items())
    # One nested <Language> per registry entry. Twilio applies provider, voice
    # and speech model per language, so a caller can switch mid-call.
    # [TO VERIFY IN LIVE TEST / DOCS] nested attribute names and am-ET support.
    languages_xml = "".join(
        "<Language "
        + " ".join(
            f"{name}={quoteattr(value)}"
            for name, value in {
                "code": item_code,
                "ttsProvider": item["tts_provider"],
                "voice": item["voice"],
                "transcriptionProvider": item["transcription_provider"],
                "speechModel": item["speech_model"],
            }.items()
        )
        + "/>"
        for item_code in languages.supported_codes()
        for item in [languages.entry(item_code)]
    )

    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response><Connect>"
        f"<ConversationRelay {rendered}>{languages_xml}</ConversationRelay>"
        "</Connect></Response>"
    )
