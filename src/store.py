"""SQLite booking store. Standard library only: one file, one table.

A booking is one row. The unique key on day and time is what stops two callers
from taking the same slot. The store holds one connection with a lock, so a
thread pool can use it safely.
"""

from __future__ import annotations

import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = "bookings.sqlite3"
ENV_PATH = "BOOKINGS_DB_PATH"

SCHEMA = """
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_date TEXT NOT NULL,
    booking_time TEXT NOT NULL,
    name TEXT NOT NULL,
    party_size INTEGER NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE (booking_date, booking_time)
)
"""


class BookingStore:
    """One SQLite file for the bookings of one business."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = str(path or os.environ.get(ENV_PATH, "").strip() or DEFAULT_DB_PATH)
        self._lock = threading.Lock()
        self._conn: sqlite3.Connection | None = sqlite3.connect(
            self.path, check_same_thread=False, timeout=5.0
        )
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute(SCHEMA)
            self._conn.commit()

    def book(
        self,
        *,
        day: str,
        time: str,
        name: str,
        party_size: int,
        phone: str = "",
    ) -> dict[str, Any] | None:
        """Save one booking. Returns the row, or None if the slot is taken."""
        connection = self._connection()
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._lock:
            try:
                cursor = connection.execute(
                    "INSERT INTO bookings"
                    " (booking_date, booking_time, name, party_size, phone, created_at)"
                    " VALUES (?, ?, ?, ?, ?, ?)",
                    (day, time, name, int(party_size), phone, created_at),
                )
                connection.commit()
            except sqlite3.IntegrityError:
                connection.rollback()
                return None
        return {
            "id": int(cursor.lastrowid or 0),
            "day": day,
            "time": time,
            "name": name,
            "party_size": int(party_size),
            "phone": phone,
            "created_at": created_at,
        }

    def taken_times(self, day: str) -> set[str]:
        """The times already booked on one day."""
        connection = self._connection()
        with self._lock:
            rows = connection.execute(
                "SELECT booking_time FROM bookings WHERE booking_date = ?", (day,)
            ).fetchall()
        return {str(row["booking_time"]) for row in rows}

    def count(self) -> int:
        """How many bookings the business has. Used by tests and the health check."""
        connection = self._connection()
        with self._lock:
            row = connection.execute("SELECT COUNT(*) AS total FROM bookings").fetchone()
        return int(row["total"]) if row is not None else 0

    def close(self) -> None:
        """Close the file. Safe to call more than once."""
        with self._lock:
            if self._conn is None:
                return
            try:
                self._conn.close()
            finally:
                self._conn = None

    def _connection(self) -> sqlite3.Connection:
        if self._conn is None:
            raise sqlite3.ProgrammingError("the booking store is closed")
        return self._conn
