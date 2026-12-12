"""Shared pytest setup: make the repository root importable.

Every test also gets a clean booking list in memory and a text sender that
sends nothing, so a test run never writes a real file or a real message.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.store import BookingStore  # noqa: E402
from src.tools import appointments, messaging  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_business_data():
    appointments.use_store(BookingStore(":memory:"))
    messaging.set_sms_sender(lambda to, body: None)
    yield
    appointments.use_store(BookingStore(":memory:"))
    messaging.set_sms_sender(None)
