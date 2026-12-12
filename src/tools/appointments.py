"""Appointment tools: check free times for one day.

Tools return a short, speakable sentence. They never raise to the caller and
never return None, an error code or a stack trace.
"""

from __future__ import annotations

from datetime import date

MAX_PARTY_SIZE = 12
SLOTS = ("09:00", "11:00", "14:00", "16:00")
BUSY: set[tuple[str, str]] = set()

SCHEMA: dict = {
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

    free = [slot for slot in SLOTS if (day.isoformat(), slot) not in BUSY]
    if not free:
        return f"Sorry, {day.isoformat()} is fully booked. Would you like me to check another day?"
    if len(free) == 1:
        times = f"only {free[0]}"
    else:
        times = ", ".join(free[:-1]) + f" and {free[-1]}"
    return f"For {size} on {day.isoformat()} we have {times}. Which time would you like?"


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
