"""Thin wrapper around the Gemini SDK.

Two promises: a turn always returns a string, and a slow or broken model
returns the caller's fallback sentence instead of silence.
"""

from __future__ import annotations

import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from typing import Any, Callable, Iterable

from src import tools as business_tools
from src.config import DEFAULT_MODEL, DEFAULT_TIMEOUT_SECONDS, DEFAULT_TOOL_TIMEOUT_SECONDS

logger = logging.getLogger("voice-agent")

_UNSET = object()
MAX_TOOL_ROUNDS = 3
ToolNote = Callable[[str, str], None]

# Spoken when one tool runs past its cap. The sentence, not a stack trace.
TOOL_TIMEOUT_REPLY = "Sorry, that is taking too long. Please ask me again in a moment."


class VoiceLLM:
    """One model wrapper per app. History is passed in on every turn."""

    def __init__(
        self,
        *,
        client: Any | None = None,
        api_key: Any = _UNSET,
        model: str = DEFAULT_MODEL,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        tool_timeout_seconds: float = DEFAULT_TOOL_TIMEOUT_SECONDS,
        max_tool_rounds: int = MAX_TOOL_ROUNDS,
        tool_schemas: Iterable[dict] | None = None,
        dispatch: Callable[[str, dict], str] | None = None,
    ) -> None:
        self._client = client
        self._api_key = os.environ.get("GEMINI_API_KEY", "") if api_key is _UNSET else api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.tool_timeout_seconds = tool_timeout_seconds
        self.max_tool_rounds = max(1, int(max_tool_rounds))
        self.tool_schemas = list(
            business_tools.tool_schemas() if tool_schemas is None else tool_schemas
        )
        self._dispatch = dispatch or business_tools.dispatch
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="voice-llm")
        self._config: Any = None

    # -- public ---------------------------------------------------------
    def answer(
        self,
        *,
        system_prompt: str,
        history: list[dict[str, str]],
        user_text: str,
        fallback: str,
        language: str | None = None,
        on_tool_result: ToolNote | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> str:
        """Return the spoken answer, or the fallback sentence. Never raises.

        `language` is handed to every tool, so a tool can answer in the
        language of the call. A tool without that parameter ignores it.
        `on_tool_result` receives each tool name and its sentence, so the
        caller can keep a short note in the call history. `should_stop` is
        asked before the model call and before a tool runs; when it is True
        the turn answers with the fallback and runs no tool.
        """
        client = self._ensure_client()
        if client is None:
            return fallback

        try:
            contents = self._contents(history, user_text)
            config = self._build_config(system_prompt)
        except Exception:  # noqa: BLE001 - bad SDK state must not break the call
            return fallback

        for _ in range(self.max_tool_rounds):
            if _stopped(should_stop):
                return fallback
            response = self._generate(client, contents, config)
            if response is None:
                return fallback

            calls = _function_calls(response)
            if calls:
                if _stopped(should_stop):
                    return fallback
                self._append_tool_turn(contents, calls, language, on_tool_result)
                continue

            text = (getattr(response, "text", None) or "").strip()
            return text or fallback
        return fallback

    def close(self) -> None:
        """Stop the worker threads. Safe to call more than once."""
        self._executor.shutdown(wait=False)

    # -- internals ------------------------------------------------------
    def _ensure_client(self) -> Any | None:
        if self._client is not None:
            return self._client
        if not self._api_key:
            return None
        try:
            from google import genai

            self._client = genai.Client(api_key=self._api_key)
        except Exception:  # noqa: BLE001 - missing package or bad key
            return None
        return self._client

    def _generate(self, client: Any, contents: list, config: Any) -> Any | None:
        future = self._executor.submit(
            client.models.generate_content,
            model=self.model,
            contents=contents,
            config=config,
        )
        try:
            return future.result(timeout=self.timeout_seconds)
        except FutureTimeout:
            future.cancel()
            return None
        except Exception:  # noqa: BLE001 - provider error becomes a spoken apology
            return None

    def _build_config(self, system_prompt: str) -> Any:
        if self._config is None:
            from google.genai import types

            declarations = [types.FunctionDeclaration(**schema) for schema in self.tool_schemas]
            self._config = types.GenerateContentConfig(
                system_instruction=system_prompt,
                tools=[types.Tool(function_declarations=declarations)] if declarations else None,
            )
        return self._config

    def _contents(self, history: list[dict[str, str]], user_text: str) -> list:
        from google.genai import types

        contents: list = []
        for turn in history:
            stored = str(turn.get("role") or "")
            role = "model" if stored in {"model", "assistant"} else "user"
            text = str(turn.get("text") or "")
            if stored == "tool" and text:
                # A short note about an earlier tool outcome, not caller speech.
                text = f"Tool result: {text}"
            if text:
                contents.append(types.Content(role=role, parts=[types.Part(text=text)]))
        contents.append(types.Content(role="user", parts=[types.Part(text=user_text)]))
        return contents

    def _append_tool_turn(
        self,
        contents: list,
        calls: list,
        language: str | None = None,
        on_tool_result: ToolNote | None = None,
    ) -> None:
        """Record the model's tool request and our tool result in the history."""
        from google.genai import types

        request_parts = [
            types.Part(function_call=types.FunctionCall(name=call["name"], args=call["args"]))
            for call in calls
        ]
        contents.append(types.Content(role="model", parts=request_parts))

        result_parts = []
        for call in calls:
            args = dict(call["args"])
            if language:
                # The registry drops this for a tool that does not take it.
                args.setdefault("language", language)
            result = self._run_tool(call["name"], args)
            _notify_tool_result(on_tool_result, call["name"], result)
            result_parts.append(
                types.Part.from_function_response(name=call["name"], response={"result": result})
            )
        contents.append(types.Content(role="user", parts=result_parts))

    def _run_tool(self, name: str, args: dict) -> str:
        """Run one tool with a deadline, so a hung tool cannot hold the line.

        The worker is a daemon thread, so a tool that never returns cannot
        block process exit. Python cannot kill the thread, so the call ends
        with a spoken sentence and the thread is left to finish or die.
        """
        box: dict[str, str] = {}

        def work() -> None:
            try:
                box["result"] = str(self._dispatch(name, args))
            except Exception:  # noqa: BLE001 - a tool must never break the call
                logger.warning("tool %s failed", name, exc_info=True)
                box["result"] = business_tools.FAILED_TOOL_REPLY

        worker = threading.Thread(target=work, name="voice-tool", daemon=True)
        worker.start()
        worker.join(self.tool_timeout_seconds)
        if worker.is_alive():
            logger.warning(
                "tool %s hit the %.1fs cap", name, self.tool_timeout_seconds
            )
            return TOOL_TIMEOUT_REPLY
        return (box.get("result") or "").strip() or business_tools.FAILED_TOOL_REPLY


def _stopped(should_stop: Callable[[], bool] | None) -> bool:
    """Ask the turn owner (the call session) whether to stop now."""
    if should_stop is None:
        return False
    try:
        return bool(should_stop())
    except Exception:  # noqa: BLE001 - a broken check must not break the call
        return False


def _notify_tool_result(callback: ToolNote | None, name: str, result: str) -> None:
    if callback is None:
        return
    try:
        callback(name, result)
    except Exception:  # noqa: BLE001 - a note must not break the turn
        logger.warning("tool note failed for %s", name, exc_info=True)


def _function_calls(response: Any) -> list[dict]:
    raw = getattr(response, "function_calls", None) or []
    calls: list[dict] = []
    for call in raw:
        name = getattr(call, "name", "") or ""
        args = getattr(call, "args", None) or {}
        try:
            payload = dict(args)
        except Exception:  # noqa: BLE001 - weird provider shape
            payload = {}
        if name:
            calls.append({"name": name, "args": payload})
    return calls
