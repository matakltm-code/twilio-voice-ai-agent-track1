"""Spoken text rules: greeting, system prompt and fallback sentences.

Every sentence a caller hears lives here, next to the language registry. A new
language needs its three sentences in `src/languages/__init__.py`; the wording
rules below then work for it unchanged.
"""

from __future__ import annotations

from src.config import DEFAULT_BUSINESS_NAME
from src.languages import DEFAULT_LANGUAGE, entry, is_supported, supported_codes


def supported_languages() -> list[str]:
    return supported_codes()


def greeting(language: str = DEFAULT_LANGUAGE, business_name: str = DEFAULT_BUSINESS_NAME) -> str:
    """The first sentence the caller hears, in the given language."""
    template = entry(language)["greeting"]
    return template.format(business=_clean_business(business_name))


def fallback_sentence(language: str = DEFAULT_LANGUAGE) -> str:
    """One short sentence for a failed turn. The caller never hears silence."""
    return entry(language)["fallback"]


def repeat_sentence(language: str = DEFAULT_LANGUAGE) -> str:
    """One short sentence for an empty or unheard turn."""
    return entry(language)["repeat"]


def switch_sentence(language: str = DEFAULT_LANGUAGE) -> str:
    """Confirm the new language after a switch. Spoken in the new language."""
    return entry(language)["switched"]


def sms_confirmation(
    language: str = DEFAULT_LANGUAGE,
    *,
    name: str,
    party_size: int,
    day: str,
    time: str,
    reference: int,
) -> str:
    """The booking text message, in the language of the call.

    The template is data in the language registry, next to the spoken
    sentences, so a new language brings its own text message with it.
    """
    template = entry(language)["sms_confirmation"]
    return template.format(
        name=str(name).strip(),
        party_size=int(party_size),
        day=str(day).strip(),
        time=str(time).strip(),
        reference=int(reference),
    )


def unsupported_sentence() -> str:
    """English sentence that names the languages we do speak.

    Used when the caller or the speech provider asks for a language we do not
    have, so the caller hears a choice instead of silence.
    """
    labels = [entry(code)["label"] for code in supported_codes()]
    spoken = ", ".join(labels[:-1]) + " and " + labels[-1] if len(labels) > 1 else labels[0]
    return f"Sorry, I speak only {spoken}. Please tell me which one you prefer."


def build_system_prompt(
    language: str = DEFAULT_LANGUAGE,
    business_name: str = DEFAULT_BUSINESS_NAME,
) -> str:
    """The instruction block for the model. Voice rules live here."""
    active = entry(language)
    label = active["label"]
    code = language if is_supported(language) else DEFAULT_LANGUAGE
    business = _clean_business(business_name)
    languages_line = ", ".join(f"{entry(item)['label']} ({item})" for item in supported_codes())

    return (
        f"You are the phone assistant for {business}, a small business in Ethiopia.\n"
        f"Active language: {label} ({code}). Answer only in {label}.\n"
        f"The caller may speak {languages_line}. If they change language, answer in their language.\n"
        "\nVoice rules:\n"
        "- Keep every answer short: one to three sentences, under 40 words.\n"
        "- Speak numbers, dates and times as words a person can say out loud.\n"
        "- Never use markdown, lists, bullet points, emoji, symbols or web links.\n"
        "- Ask one question at a time and wait for the answer.\n"
        "- Say the booking details back before you confirm them.\n"
        "\nBusiness rules:\n"
        f"- Use the tools for real data about {business}. Never invent prices, times, stock or policy.\n"
        "- Check free times before you book, and book only a time the tool offered.\n"
        "- If a tool returns nothing useful, say you cannot check it and offer a callback.\n"
        "- Do not promise anything the tools did not confirm.\n"
        "- If the caller asks for a person, offer a callback and stop selling.\n"
        "\nSafety:\n"
        "- Never read out internal error text, tool names or code.\n"
        "- Never ask for a card number or a password.\n"
    )


def _clean_business(business_name: str) -> str:
    name = " ".join((business_name or "").split())
    return name or DEFAULT_BUSINESS_NAME
