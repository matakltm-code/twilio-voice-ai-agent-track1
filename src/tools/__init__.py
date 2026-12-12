"""Business tools the model may call.

To add a tool: write a plain function in a module of `src/tools/`, give it a
schema, and register it at the bottom of this file. The call flow, the session
and the model wrapper need no change.
"""

from __future__ import annotations

from src.tools.registry import FAILED_TOOL_REPLY, UNKNOWN_TOOL_REPLY, ToolRegistry
from src.tools import appointments, messaging
from src.tools.appointments import (
    MAX_PARTY_SIZE,
    SLOTS,
    book_appointment,
    check_availability,
)
from src.tools.messaging import send_sms

registry = ToolRegistry()
register_tool = registry.register
unregister_tool = registry.unregister
tool_schemas = registry.schemas
dispatch = registry.dispatch

registry.register(appointments.AVAILABILITY_SCHEMA, check_availability)
registry.register(appointments.BOOKING_SCHEMA, book_appointment)
registry.register(messaging.SCHEMA, send_sms)

__all__ = [
    "FAILED_TOOL_REPLY",
    "MAX_PARTY_SIZE",
    "SLOTS",
    "UNKNOWN_TOOL_REPLY",
    "book_appointment",
    "check_availability",
    "dispatch",
    "register_tool",
    "registry",
    "send_sms",
    "tool_schemas",
    "unregister_tool",
]
