"""FastAPI app: TwiML webhook, health check and the ConversationRelay socket."""

from __future__ import annotations

import logging
from typing import Callable

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from src import prompts
from src.config import Settings
from src.llm import VoiceLLM
from src.session import CallSession, SessionStore
from src.twiml import build_twiml

logger = logging.getLogger("voice-agent")

LlMFactory = Callable[[], VoiceLLM]


def create_app(
    *,
    settings: Settings | None = None,
    llm_factory: LlMFactory | None = None,
) -> FastAPI:
    """Build the app. Tests pass fakes here instead of patching globals."""
    settings = settings or Settings.from_env()
    app = FastAPI(title="Twilio Voice AI Agent", version="0.1.0")
    app.state.settings = settings
    app.state.sessions = SessionStore()
    app.state.llm_factory = llm_factory or _default_llm_factory(settings)

    @app.get("/health")
    async def health() -> JSONResponse:
        return JSONResponse({"status": "ok", "service": "voice-agent"})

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
        await websocket.accept()
        sessions: SessionStore = app.state.sessions
        call_sid: str | None = None

        try:
            while True:
                message = await websocket.receive_json()
                message_type = message.get("type")

                if message_type == "setup":
                    call_sid = str(message.get("callSid") or "").strip() or None
                    if call_sid:
                        sessions.create(call_sid)
                    continue

                if message_type == "prompt":
                    session = sessions.get_or_create(call_sid or "unknown-call")
                    text = str(message.get("voicePrompt") or "")
                    reply = await run_in_threadpool(_answer, app, session, text)
                    await websocket.send_json(
                        {
                            "type": "text",
                            "token": reply,
                            "last": True,
                            "lang": session.language,
                        }
                    )
                    continue

                if message_type == "interrupt":
                    session = sessions.get(call_sid or "")
                    if session is not None:
                        session.mark_interrupted()
                    continue

                # Unknown message types are ignored on purpose. New Twilio
                # message kinds must not break the call.
        except WebSocketDisconnect:
            logger.info("caller disconnected: %s", call_sid)
        except Exception:  # noqa: BLE001 - a socket error must not leak or hang
            logger.exception("socket failed for %s", call_sid)
        finally:
            if call_sid:
                sessions.remove(call_sid)

    return app


def _answer(app: FastAPI, session: CallSession, user_text: str) -> str:
    """One turn. Always returns a speakable sentence."""
    settings: Settings = app.state.settings
    language = session.language
    fallback = prompts.fallback_sentence(language)
    text = (user_text or "").strip()

    if not text:
        return prompts.repeat_sentence(language)

    session.start_turn()
    try:
        llm = app.state.llm_factory()
        reply = llm.answer(
            system_prompt=prompts.build_system_prompt(language, settings.business_name),
            history=session.history,
            user_text=text,
            fallback=fallback,
        )
    except Exception:  # noqa: BLE001 - keep the line alive
        logger.exception("answer failed for %s", session.call_sid)
        reply = fallback

    reply = (reply or "").strip() or fallback
    session.add_turn("user", text)
    session.add_turn("model", reply)
    return reply


def _default_llm_factory(settings: Settings) -> LlMFactory:
    def factory() -> VoiceLLM:
        return VoiceLLM(
            model=settings.gemini_model,
            api_key=settings.gemini_api_key or None,
            timeout_seconds=settings.llm_timeout_seconds,
        )

    return factory


app = create_app()


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=True)
