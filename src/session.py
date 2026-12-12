"""Per-call state, keyed by Twilio Call SID."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from src import languages

MAX_HISTORY_TURNS = 20


@dataclass
class CallSession:
    """One live phone call."""

    call_sid: str
    language: str = languages.DEFAULT_LANGUAGE
    history: list[dict[str, str]] = field(default_factory=list)
    detected_language: str | None = None
    detected_streak: int = 0
    interrupted: bool = False
    created_at: float = field(default_factory=time.monotonic)
    last_active: float = field(default_factory=time.monotonic)

    def touch(self) -> None:
        self.last_active = time.monotonic()

    def mark_interrupted(self) -> None:
        """The caller spoke over us: drop the answer we were preparing."""
        self.interrupted = True
        self.touch()

    def start_turn(self) -> None:
        """A new caller turn begins; any earlier interruption is spent."""
        self.interrupted = False
        self.touch()

    def switch_language(self, code: str) -> bool:
        """Change the spoken language for this call. Rejects unknown codes."""
        if not languages.is_supported(code):
            raise ValueError(f"Unsupported language: {code}")
        self.language = code
        self.detected_language = None
        self.detected_streak = 0
        self.touch()
        return True

    def note_detected_language(self, code: str) -> bool:
        """Count the same detected tag. True after two turns in a row.

        One odd transcript must not change the language of the call. The
        caller and the speech provider both make noise.
        """
        if code == self.language:
            self.detected_language = None
            self.detected_streak = 0
            return False
        if code == self.detected_language:
            self.detected_streak += 1
        else:
            self.detected_language = code
            self.detected_streak = 1
        self.touch()
        return self.detected_streak >= 2

    def add_turn(self, role: str, text: str) -> None:
        self.history.append({"role": role, "text": text})
        if len(self.history) > MAX_HISTORY_TURNS:
            self.history = self.history[-MAX_HISTORY_TURNS:]
        self.touch()


class SessionStore:
    """In-process map of Call SID to session. One process, one call each."""

    def __init__(self) -> None:
        self._sessions: dict[str, CallSession] = {}

    def create(self, call_sid: str, language: str = languages.DEFAULT_LANGUAGE) -> CallSession:
        key = _clean_sid(call_sid)
        if not languages.is_supported(language):
            raise ValueError(f"Unsupported language: {language}")
        existing = self._sessions.get(key)
        if existing is not None:
            return existing
        session = CallSession(call_sid=key, language=language)
        self._sessions[key] = session
        return session

    def get(self, call_sid: str) -> CallSession | None:
        return self._sessions.get((call_sid or "").strip())

    def get_or_create(self, call_sid: str, language: str = languages.DEFAULT_LANGUAGE) -> CallSession:
        return self.get(call_sid) or self.create(call_sid, language)

    def remove(self, call_sid: str) -> bool:
        return self._sessions.pop((call_sid or "").strip(), None) is not None

    def sweep(self, max_age_seconds: float) -> int:
        """Drop sessions that saw no activity for the given time.

        A socket that dies without a clean close never runs the cleanup in
        `src/relay.py`, so its session would stay in memory. This sweep runs
        when a new call starts. Returns the number of dropped sessions.
        """
        if max_age_seconds is None or max_age_seconds <= 0:
            return 0
        now = time.monotonic()
        stale = [
            call_sid
            for call_sid, session in self._sessions.items()
            if now - session.last_active > max_age_seconds
        ]
        for call_sid in stale:
            del self._sessions[call_sid]
        return len(stale)

    def clear(self) -> None:
        self._sessions.clear()

    def active_count(self) -> int:
        return len(self._sessions)

    def __len__(self) -> int:
        return len(self._sessions)


def _clean_sid(call_sid: str) -> str:
    key = (call_sid or "").strip()
    if not key:
        raise ValueError("call_sid must not be empty")
    return key
