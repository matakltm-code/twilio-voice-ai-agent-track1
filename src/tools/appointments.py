"""Appointment tools: check free times and book one.

Tools return a short, speakable sentence. They never raise to the caller and
never return None, an error code or a stack trace. Bookings live in
`src/store.py`, so a booked slot stays taken after a restart.
"""

from __future__ import annotations

from datetime import date

from src import languages
from src.languages import prompts
from src.store import BookingStore
from src.tools import messaging

MAX_PARTY_SIZE = 12
SLOTS = ("09:00", "11:00", "14:00", "16:00")
BOOKED_REPLY = "Sorry, that slot is already booked. Would you like another time?"
STORE_FAILED = "Sorry, I cannot reach the booking list just now. Please try again in a moment."

AVAILABILITY_SCHEMA: dict = {
    "name": "check_availability",
    "description": (
        "Check free appointment times for a given day. Use it before you offer "
        "or confirm any time. The date must be written as YYYY-MM-DD."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "date": {"type": "string", "description": "Day to check, as YYYY-MM-DD."},
            "party_size": {
                "type": "integer",
                "description": f"How many people the booking is for, 1 to {MAX_PARTY_SIZE}.",
            },
        },
        "required": ["date"],
    },
}

BOOKING_SCHEMA: dict = {
    "name": "book_appointment",
    "description": (
        "Book one appointment slot and send a text message to confirm it. "
        "Use it only after check_availability says the time is free. The date "
        "must be written as YYYY-MM-DD and the time must be one we offer."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "date": {"type": "string", "description": "Day to book, as YYYY-MM-DD."},
            "time": {
                "type": "string",
                "description": "Time to book, in 24 hour form, for example 11:00.",
            },
            "name": {"type": "string", "description": "Name the booking is for."},
            "party_size": {
                "type": "integer",
                "description": f"How many people the booking is for, 1 to {MAX_PARTY_SIZE}.",
            },
            "phone": {
                "type": "string",
                "description": "Phone number for the confirmation text, for example +251911000111.",
            },
        },
        "required": ["date", "time", "name"],
    },
}

# Older name, kept because the first schema was imported under it.
SCHEMA = AVAILABILITY_SCHEMA

_store: BookingStore | None = None


def use_store(store: BookingStore) -> None:
    """Use this store for every booking. Tests pass an empty one."""
    global _store
    _store = store


def store() -> BookingStore:
    """The store in use. The default file opens on the first booking."""
    global _store
    if _store is None:
        _store = BookingStore()
    return _store


def check_availability(date: str = "", party_size: int = 1) -> str:
    """Return the free times for one day as a spoken sentence."""
    day = _parse_day(date)
    if day is None:
        return "Sorry, I did not catch that date. Please give me the day, for example the fifteenth of January."
    if day < _today():
        return "I can only check days from today onward. Which day would you like?"

    size = _party_size(party_size)
    if size is None:
        return f"Sorry, I can take bookings for one to {MAX_PARTY_SIZE} people. How many will come?"

    try:
        taken = store().taken_times(day.isoformat())
    except Exception:  # noqa: BLE001 - a broken store must not break the call
        return STORE_FAILED

    free = [slot for slot in SLOTS if slot not in taken]
    if not free:
        return f"Sorry, {day.isoformat()} is fully booked. Would you like me to check another day?"
    return f"For {size} on {day.isoformat()} we have {_spoken_times(free)}. Which time would you like?"


def book_appointment(
    date: str = "",
    time: str = "",
    name: str = "",
    party_size: int = 1,
    phone: str = "",
    language: str = languages.DEFAULT_LANGUAGE,
) -> str:
    """Book one slot, save it and send a text. Returns one spoken sentence.

    `language` is the language of the call. The call flow fills it in, and the
    confirmation text uses it, so an Amharic call gets an Amharic text.
    """
    day = _parse_day(date)
    if day is None:
        return "Sorry, I did not catch the day. Please say it again, for example the fifteenth of January."
    if day < _today():
        return "I can only book days from today onward. Which day would you like?"

    slot = _slot(time)
    if slot is None:
        return f"I can book {_spoken_times(list(SLOTS))}. Which time works for you?"

    who = " ".join(str(name or "").split())
    if not who:
        return "Whose name should I put on the booking?"

    size = _party_size(party_size)
    if size is None:
        return f"Sorry, I can book for one to {MAX_PARTY_SIZE} people. How many will come?"

    cleaned_phone = messaging.clean_phone(phone) or ""
    try:
        row = store().book(
            day=day.isoformat(),
            time=slot,
            name=who,
            party_size=size,
            phone=cleaned_phone,
        )
    except Exception:  # noqa: BLE001 - a broken store must not break the call
        return STORE_FAILED

    if row is None:
        return (
            f"Sorry, {slot} on {day.isoformat()} is already booked. "
            "Would you like another time?"
        )

    spoken = f"Okay, I booked {who} for {size} on {day.isoformat()} at {slot}."
    if not cleaned_phone:
        return f"{spoken} Would you like the details sent to a phone number?"

    sent = messaging.deliver(
        cleaned_phone,
        prompts.sms_confirmation(
            languages.normalise(language),
            name=who,
            party_size=size,
            day=day.isoformat(),
            time=slot,
            reference=row["id"],
        ),
    )
    if not sent:
        return f"{spoken} I could not send the text message, but the booking is saved."
    return f"{spoken} I sent the details to your phone as a text message."


def _spoken_times(slots: list[str]) -> str:
    if len(slots) == 1:
        return f"only {slots[0]}"
    return ", ".join(slots[:-1]) + f" and {slots[-1]}"


def _slot(raw: object) -> str | None:
    """Accept only a time we offer. 9:00 and 09:00 both work."""
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if ":" not in text:
        return None
    hour, _, minute = text.partition(":")
    if not (hour.isdigit() and minute.isdigit()):
        return None
    candidate = f"{int(hour):02d}:{int(minute):02d}"
    return candidate if candidate in SLOTS else None


def _parse_day(raw: object) -> date | None:
    if not isinstance(raw, str):
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        return None


def _party_size(raw: object) -> int | None:
    if raw is None:
        return 1
    if isinstance(raw, bool):
        return None
    try:
        size = int(str(raw).strip())
    except (TypeError, ValueError):
        return None
    return size if 1 <= size <= MAX_PARTY_SIZE else None


def _today() -> date:
    return date.today()
