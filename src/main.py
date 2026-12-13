"""FastAPI app: TwiML webhook, health check and the ConversationRelay socket.

The app is a thin transport layer. The relay loop lives in `src/relay.py` and
one turn of dialogue in `src/conversation.py`.
"""

from __future__ import annotations

import logging
import time
from typing import Callable

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import HTMLResponse, JSONResponse, Response

from src import relay, status_page
from src.config import Settings, load_env
from src.llm import VoiceLLM
from src.readiness import report as readiness_report
from src.session import SessionStore
from src.twiml import build_twiml

logger = logging.getLogger("voice-agent")

LLMFactory = Callable[[], VoiceLLM]


def create_app(
    *,
    settings: Settings | None = None,
    llm_factory: LLMFactory | None = None,
) -> FastAPI:
    """Build the app. Tests pass fakes here instead of patching globals."""
    settings = settings or _settings_from_environment()
    app = FastAPI(title="Twilio Voice AI Agent", version="0.1.0")
    app.state.settings = settings
    app.state.sessions = SessionStore()
    app.state.llm_factory = llm_factory or _default_llm_factory(settings)
    app.state.started_at = time.monotonic()

    @app.get("/")
    async def status() -> HTMLResponse:
        """A small page a person can open in a browser.

        It reads the same readiness report as `/ready`, so the two cannot
        disagree. Names only: it never shows a secret value.
        """
        return HTMLResponse(
            status_page.render(
                app.state.settings,
                active_calls=app.state.sessions.active_count(),
                uptime_seconds=time.monotonic() - app.state.started_at,
            )
        )

    @app.get("/status.json")
    async def status_json() -> JSONResponse:
        """The same facts as the page, for a script or a monitor."""
        return JSONResponse(
            status_page.summary(
                app.state.settings,
                active_calls=app.state.sessions.active_count(),
                uptime_seconds=time.monotonic() - app.state.started_at,
            )
        )

    @app.get("/health")
    async def health() -> JSONResponse:
        return JSONResponse({"status": "ok", "service": "voice-agent"})

    @app.get("/ready")
    async def ready() -> JSONResponse:
        """What is missing before a real call. Names only, never values."""
        return JSONResponse(readiness_report(app.state.settings))

    @app.post("/twiml")
    async def twiml_webhook(request: Request) -> Response:
        # Twilio posts the call details as form fields; we only need the URL.
        await request.form()
        try:
            xml = build_twiml(app.state.settings)
        except ValueError as exc:
            logger.error("TwiML cannot be built: %s", exc)
            return Response("Voice server is not configured.", status_code=500)
        return Response(xml, media_type="application/xml")

    @app.websocket("/ws")
    async def relay_socket(websocket: WebSocket) -> None:
        await relay.serve(
            websocket,
            sessions=app.state.sessions,
            settings=app.state.settings,
            llm_factory=app.state.llm_factory,
        )

    return app


def _settings_from_environment() -> Settings:
    """Read `.env` once at startup, then build settings.

    Real environment values win over the file, and an injected `Settings`
    (tests) skips this path completely. `Settings.from_env` stays pure.
    """
    load_env()
    return Settings.from_env()


def _default_llm_factory(settings: Settings) -> LLMFactory:
    """One model wrapper for the app, built on the first turn.

    A new wrapper per turn would start a new thread pool per turn and lose the
    SDK client, so tests and a busy line would both pay for it.
    """
    shared: VoiceLLM | None = None

    def factory() -> VoiceLLM:
        nonlocal shared
        if shared is None:
            shared = VoiceLLM(
                model=settings.gemini_model,
                api_key=settings.gemini_api_key or None,
                timeout_seconds=settings.llm_timeout_seconds,
                tool_timeout_seconds=settings.tool_timeout_seconds,
            )
        return shared

    return factory


app = create_app()


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    # A host such as Cloud Run sets PORT. HOST stays 0.0.0.0 inside a container.
    server = app.state.settings
    uvicorn.run(
        "src.main:app",
        host=server.http_host,
        port=server.http_port,
        reload=True,
    )
