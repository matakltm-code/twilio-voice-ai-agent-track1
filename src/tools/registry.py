"""A registry of business tools: one schema, one plain function, one sentence.

The model reads the schemas. `dispatch` runs a tool by name and always returns
a speakable sentence, so a broken tool can never break the call.
"""

from __future__ import annotations

import inspect
from typing import Callable, Mapping

Tool = Callable[..., object]

UNKNOWN_TOOL_REPLY = "Sorry, I cannot do that here. I can check appointment times for you."
FAILED_TOOL_REPLY = "Sorry, that did not work just now. Please tell me the day again."
EMPTY_TOOL_REPLY = "Sorry, I have no answer for that just now."


class ToolRegistry:
    """Name to function map, plus the schemas that describe them."""

    def __init__(self) -> None:
        self._tools: dict[str, tuple[Tool, dict]] = {}

    def register(self, schema: Mapping, func: Tool) -> None:
        """Add one tool. `schema` is the model-facing declaration."""
        name = str((schema or {}).get("name") or "").strip()
        if not name:
            raise ValueError("a tool schema needs a name")
        if not callable(func):
            raise ValueError(f"tool {name} must be callable")
        if _is_async(func):
            # A coroutine can never be spoken: refuse it now, not at call time.
            raise ValueError(f"tool {name} must be a plain function, not async")
        self._tools[name] = (func, dict(schema))

    def unregister(self, name: str) -> bool:
        return self._tools.pop((name or "").strip(), None) is not None

    def schemas(self) -> list[dict]:
        return [dict(schema) for _, schema in self._tools.values()]

    def names(self) -> list[str]:
        return list(self._tools)

    def dispatch(self, name: str, args: Mapping | None = None) -> str:
        """Run a tool by name. Unknown names and bad arguments get a sentence."""
        found = self._tools.get((name or "").strip())
        if found is None:
            return UNKNOWN_TOOL_REPLY

        func, _schema = found
        payload = dict(args or {})
        accepted = set(inspect.signature(func).parameters)
        filtered = {key: value for key, value in payload.items() if key in accepted}
        try:
            result = func(**filtered)
        except Exception:  # noqa: BLE001 - a tool must never break the call
            return FAILED_TOOL_REPLY
        if inspect.isawaitable(result):
            # A sync wrapper can still return a coroutine. Close it and speak.
            close = getattr(result, "close", None)
            if callable(close):
                close()
            return FAILED_TOOL_REPLY
        text = "" if result is None else str(result).strip()
        return text or EMPTY_TOOL_REPLY


def _is_async(func: Tool) -> bool:
    """True for `async def` functions and callables with an async `__call__`."""
    if inspect.iscoroutinefunction(func):
        return True
    return inspect.iscoroutinefunction(getattr(type(func), "__call__", None))
