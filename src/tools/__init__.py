"""Business tools the model may call.

To add a tool: write a plain function in a module of `src/tools/`, give it a
schema, and register it at the bottom of this file. The call flow, the session
and the model wrapper need no change.
"""

from __future__ import annotations

from src.tools.registry import FAILED_TOOL_REPLY, UNKNOWN_TOOL_REPLY, ToolRegistry
from src.tools import appointments
from src.tools.appointments import BUSY, MAX_PARTY_SIZE, SLOTS, check_availability

registry = ToolRegistry()
register_tool = registry.register
unregister_tool = registry.unregister
tool_schemas = registry.schemas
dispatch = registry.dispatch

registry.register(appointments.SCHEMA, check_availability)

__all__ = [
    "BUSY",
    "FAILED_TOOL_REPLY",
    "MAX_PARTY_SIZE",
    "SLOTS",
    "UNKNOWN_TOOL_REPLY",
    "check_availability",
    "dispatch",
    "register_tool",
    "registry",
    "tool_schemas",
    "unregister_tool",
]
