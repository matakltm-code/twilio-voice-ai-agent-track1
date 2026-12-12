# Architecture & File Audit — Track 1 Voice Agent

Comparison target: `src/` (ours) vs `reference-projects/twilio-cr-gemini-python`
(Ref A) and `reference-projects/gemini-live-api-examples` (Ref B).

Mode: read-only. No repository change in the audit itself. Every unconfirmed
platform claim is tagged `[TO VERIFY IN LIVE TEST / DOCS]`.

Audit date: 12 December 2026. Code state: commit `b4d28ad` (Cycle 2 done).

---

## 1. File maps (observed, not guessed)

### Reference A — `reference-projects/twilio-cr-gemini-python`

| File | Responsibility |
| --- | --- |
| `main.py` | FastAPI app, config at import, `/twiml`, `/ws`, whole call loop |
| `tools.py` | `get_store_hours(location, day_of_week)`, `STORE_HOURS`, `LOCATION_ALIASES` |
| `requirements.txt` | `google-genai`, `python-dotenv`, `uvicorn`, `fastapi`, `websockets` |
| `.env.example` | `GOOGLE_API_KEY`, `NGROK_URL` |
| `.devcontainer/` | dev container only |
| (none) | no tests, no license, no CI, no Dockerfile |

### Reference B — `reference-projects/gemini-live-api-examples`

| File | Responsibility |
| --- | --- |
| `gemini-live-genai-python-sdk/main.py` | `/ws` (browser audio), `/twilio/inbound`, `/twilio/outbound`, `/twilio/stream`; CORS; static mount; `MODEL` default `gemini-4-live` |
| `gemini-live-genai-python-sdk/twilio_handler.py` | `TwilioHandler.handle_media_stream`, μ-law to PCM, frame buffering, `{"event":"clear"}` |
| `gemini-live-genai-python-sdk/gemini_live.py` | `GeminiLive.start_session` async generator, send/receive tasks, tool dispatch |
| `gemini-live-genai-python-sdk/Dockerfile`, `deployment_cloud_run.md` | container + Cloud Run deploy |
| `gemini-live-genai-python-sdk/frontend/` | browser demo |
| `gemini-live-ephemeral-tokens-websocket/server.py` | `aiohttp`, `POST /api/token`, `auth_tokens.create` |
| `command-line/python/` | mic and CLI demos |
| (none) | no tests, no license |

### Ours — `src/`

| Module | Responsibility |
| --- | --- |
| `main.py` | `create_app(settings=, llm_factory=)`, `/health`, `/twiml`, `/ws`, `_default_llm_factory` |
| `relay.py` | `serve`, `text_reply`, `call_sid_from`, `prompt_text`, `detected_tag`, `switch_language_message` |
| `conversation.py` | `answer(...)` — one turn: prompt, model, history, fallback |
| `twiml.py` | `build_twiml(settings)` — `<ConversationRelay>` plus one nested `<Language>` per registry code |
| `session.py` | `CallSession`, `SessionStore` (create, get, get_or_create, remove, clear, active_count) |
| `llm.py` | `VoiceLLM.answer`, `_generate` (thread plus timeout), `_function_calls`, `_append_tool_turn` |
| `config.py` | `Settings.from_env`, `ws_url()`, `_positive_float` |
| `languages/__init__.py` | registry `LANGUAGES`, `SPOKEN_ALIASES`, `match_tag`, `spoken_request`, `normalise` |
| `languages/prompts.py` | `greeting`, `fallback_sentence`, `repeat_sentence`, `switch_sentence`, `unsupported_sentence`, `build_system_prompt` |
| `tools/registry.py` | `ToolRegistry` register and dispatch, signature filtering, sentence fallbacks |
| `tools/appointments.py` | `check_availability` only; `BUSY` is an in-memory `set` |
| `tests/` (11 files) | tests with no network; fakes injected (last full run: `103 passed`) |

---

## 2. Side-by-side by concern

### 2.1 Call entry and transport

| Concern | Ref A | Ref B | Ours |
| --- | --- | --- | --- |
| Voice product | ConversationRelay | Media Streams (`<Connect><Stream>`) | ConversationRelay |
| TwiML | inline f-string in `main.py` | inline f-string in `main.py` | `twiml.py`, XML-escaped with `quoteattr` |
| URL source | `NGROK_URL` only, `wss://` hardcoded | `TWILIO_APP_HOST or "localhost:8000"` | `PUBLIC_BASE_URL` or `TWILIO_APP_HOST` via `Settings.ws_url()`; `http` to `ws`, `https` to `wss` |
| Bad config | raises at import | falls back to localhost | `ValueError` becomes a 500 on `/twiml` |
| Health check | none | none | `GET /health` |
| Outbound call | none | `POST /twilio/outbound` via `twilio.rest.Client` | none |

### 2.2 Per-call session and cleanup

| Concern | Ref A | Ref B | Ours |
| --- | --- | --- | --- |
| Key | `call_sid` from `setup` | `streamSid` and `callSid` from `start` | `call_sid` from `setup`, in `SessionStore` |
| Store | plain dict of SDK chat objects | per-socket local state | `SessionStore` with typed `CallSession` |
| Missing SID | `continue`, so the prompt is lost | not applicable | `UNKNOWN_CALL` fallback key |
| Cleanup | only on `WebSocketDisconnect` | `finally: gemini_task.cancel()`, socket close | `finally: sessions.remove(call_sid)` for disconnect and for any exception |
| Stale sessions | leak on other errors | not applicable | leak if the socket never closes; `active_count()` exists but no TTL reaper |

### 2.3 LLM orchestration, turn-taking, tools

| Concern | Ref A | Ref B | Ours |
| --- | --- | --- | --- |
| Model call | `client.chats.create(...)` per call, `.send_message()` | Live API `client.aio.live.connect`, audio streaming | `client.models.generate_content` per turn, history rebuilt each turn |
| Model name | `gemini-3.5-flash-lite` in `main.py`, `gemini-2.5-flash` in `README.md` (inconsistent) | `MODEL` env, default `gemini-4-live` | `gemini-2.5-flash` `[TO VERIFY IN LIVE TEST / DOCS]` |
| Timeout | none | none explicit | `LLM_TIMEOUT_SECONDS` (default 8) on a `ThreadPoolExecutor` |
| Failure path | exception kills the turn, no text sent | error event yielded, stream may live | any error becomes a spoken `fallback_sentence(language)` |
| Tool loop | SDK chat object, no cap | `tool_mapping`, `session.send_tool_response`, `except` returns `"Error: {e}"` | `ToolRegistry.dispatch`, `max_tool_rounds=3`, unknown, failed and empty each get a plain sentence |
| Tool errors spoken | error text may reach the caller | `"Error: {e}"` can reach the model | never; the caller hears a fixed sentence |
| Barge-in | `interrupt` only prints | `audio_interrupt_callback` clears the buffer and sends `{"event":"clear"}` | `session.mark_interrupted()` sets a flag only |
| Streaming to caller | one `{"type":"text","token",last:true}` | audio frames in 160-byte μ-law | one `{"type":"text","token",last:true,"lang"}` |

### 2.4 Config and deployment readiness

| Concern | Ref A | Ref B | Ours |
| --- | --- | --- | --- |
| Config | module-level `os.getenv` plus `load_dotenv()` | module-level `os.getenv` | frozen `Settings` dataclass, `from_env(env=)` injectable |
| Key handling | raises at import when the key is missing | client built with a `None` key | no key means `VoiceLLM` returns the fallback, no crash |
| Container | no Dockerfile | `Dockerfile` plus `deployment_cloud_run.md` | none |
| CI | none | none | `.github/workflows/ci.yml`, run #48996184133 = success |
| Tests | none | none | full suite, no network |

### 2.5 Multilingual support

| Concern | Ref A | Ref B | Ours |
| --- | --- | --- | --- |
| Language | English only, one `WELCOME_GREETING` constant | English prompt, voice `"Fola"` as a literal | registry `en-US` and `am-ET`, data only |
| TwiML languages | `ttsProvider="ElevenLabs" voice="FGY2WhTYpPnrIDTdsKH5"` literals | not applicable | one `<Language code= ttsProvider= voice= transcriptionProvider= speechModel=>` per entry |
| Switch mid-call | none | none | by spoken name (`spoken_request`) or by two equal STT `lang` tags (`note_detected_language`) |
| Unknown language | not applicable | not applicable | `match_tag` returns `None`; first turn speaks `unsupported_sentence()` and names both |
| Extensibility proof | not applicable | not applicable | `tests/test_languages.py` adds `fr-FR` as data only |
| `am-ET` STT and TTS pair | not applicable | not applicable | `ElevenLabs` plus `Deepgram nova-3` `[TO VERIFY IN LIVE TEST / DOCS]` |

---

## 3. Where our design is stronger

- **Testable seams.** `create_app(settings=, llm_factory=)` and `serve(responder=)` let tests replace the model and the turn logic. Neither reference has a seam or a test.
- **No silent turn.** `VoiceLLM.answer` returns the active-language fallback on a missing key, SDK error, timeout, empty text, or used-up tool rounds. Ref A returns nothing on an exception.
- **Real timeout.** Ref A blocks on `send_message()` with no bound. We bound every model call at `LLM_TIMEOUT_SECONDS`.
- **Tool safety.** `ToolRegistry.dispatch` filters keyword arguments by signature, catches exceptions, and never returns `None` or a stack trace. Ref B leaks `"Error: {e}"` into the model.
- **Language is data.** A new language is one registry entry plus one alias. TwiML, prompts and session code need no edit. Both references hardcode English.
- **Fact discipline.** `[TO VERIFY IN LIVE TEST / DOCS]` marks the model name, the voices, the STT model and the switch message. No reference file marks anything unverified.
- **No `audioop`.** Ref B `twilio_handler.py` imports `audioop`, which is removed in Python 3.13. `AGENTS.md` forbids it and `src/` does not use it.
- **Config is one place.** `Settings` replaces scattered `os.getenv` calls at import time.
- **Cleanup on every exit path.** Ref A cleans up only for `WebSocketDisconnect`. Our `finally` also covers socket exceptions.
- **CI gate.** The first Actions run passed both jobs (`syntax check`, `pytest`). Neither reference has CI.

## 4. Gaps and trade-offs to settle before Cycle 3

| # | Gap | Evidence | Impact | Action |
| --- | --- | --- | --- | --- |
| 1 | Interruption has no effect on the turn in flight | `relay.py` reads messages in one `while True` loop; `session.mark_interrupted()` is set but `conversation.answer` never reads `session.interrupted`, and no pending-answer store exists | barge-in is a flag only; the caller hears the old answer finish | Cycle 4: read the flag before send, or send a stop or clear for the pending answer `[TO VERIFY IN LIVE TEST / DOCS]` |
| 2 | No `dtmf` message handling | `relay.py` handles `setup`, `prompt` and `interrupt` only; other types are ignored by design | plan §2.4 "press 1 for Amharic" is not built | add a DTMF branch with a test |
| 3 | Booking tools missing | `tools/appointments.py` has only `check_availability`; `BUSY` is an in-memory `set` | Cycle 3 goal (book, confirm, SMS, row in the database) is unmet | Cycle 3: SQLite store, `book_appointment`, `send_sms` |
| 4 | No SMS path and no Twilio REST client | `requirements.txt` has no `twilio` package | the "real SMS" judging point is unmet | ask before you add the dependency |
| 5 | No outbound call trigger | Ref B has `/twilio/outbound`; we have none | the submission needs a number or a trigger | decide in Cycle 5 |
| 6 | No container or deploy doc | Ref B has `Dockerfile` and `deployment_cloud_run.md`; our root has no `Dockerfile` | the host step is undocumented | Cycle 5 |
| 7 | No session TTL or reaper | `SessionStore.active_count()` is unused; removal happens only on disconnect | an abandoned socket keeps memory | add a max-age sweep |
| 8 | No per-turn latency log | no timing code in `relay.py` or `llm.py` | the Cycle 4 goal "median under two seconds" cannot be measured | add a timing log |
| 9 | Function-call history not kept | `session.history` stores plain text turns; `_append_tool_turn` edits only the local `contents` list | a later turn cannot see an earlier tool call | acceptable; note it |
| 10 | No `<Failover>` | plan §2.4 lists it; `twiml.py` has no `Failover` | a provider outage becomes a failed call | after the live test |
| 11 | `multi` auto-detect unused | the registry uses fixed `en-US` and `am-ET` entries | Amharic auto-detect is untested | keep manual selection; test `multi` only if wanted |
| 12 | Switch message shape unverified | `switch_language_message` returns `{"type":"switchLanguage","language","ttsLanguage","transcriptionLanguage"}` | the whole switch path depends on it | `[TO VERIFY IN LIVE TEST / DOCS]` on the first live call |
| 13 | Executor never shut down | `VoiceLLM._executor` has no `shutdown()` | harmless in tests, untidy in a long run | optional |
| 14 | Model name disagreement in the reference repo | Ref A uses `gemini-3.5-flash-lite` in `main.py` and `gemini-2.5-flash` in its README; ours uses `gemini-2.5-flash` | the first real call may fail | `[TO VERIFY IN LIVE TEST / DOCS]` |

## 5. Items NOT adopted, on purpose

- **Media Streams and Gemini Live audio path.** It gives audio-to-audio and native barge-in, but it needs `audioop`-style resampling (forbidden here) and it moves STT, TTS and language control away from Twilio. Ref B `twilio_handler.py` shows the cost. Keep it as the documented alternative only.
- **Ephemeral tokens** (`gemini-live-ephemeral-tokens-websocket/server.py`). They are needed only when the browser talks to Gemini directly. Our server holds the key, so we do not need them.
- **Browser frontend, CORS and static mount** from Ref B. A phone-only Track 1 entry does not need them.
- **One SDK chat object per call** from Ref A. Our explicit history is easier to bound and to test. The trade-off is item 9 above.

## 6. Status after the small-gap pass

Closed with tests in `src/` and `tests/`:

| Item | What changed | Test |
| --- | --- | --- |
| 1. Barge-in | `relay.serve` writes the answer in a task and cancels it on `interrupt` | `test_interrupt_drops_the_answer_that_is_still_being_written` |
| 2. DTMF | `dtmf` branch, `languages.code_for_digit`; `1` is the first registry entry | `test_dtmf_digit_switches_language_and_confirms_it` |
| 7. Session TTL | `SessionStore.sweep`, `SESSION_MAX_AGE_SECONDS` | `test_sweep_removes_only_stale_sessions` |
| 8. Latency log | one `turn_seconds` line per turn in `conversation.answer` | `test_answer_logs_the_turn_duration_for_latency` |
| 13. Executor | `VoiceLLM.close()`, and one wrapper per app instead of one per turn | `test_default_factory_reuses_one_model_wrapper` |

Still open: items 3 to 6 and 9 to 12. Items 3 and 4 are Cycle 3 work.
The exact Twilio `dtmf` message type and field name stay
`[TO VERIFY IN LIVE TEST / DOCS]`.

## 7. Recommended order before Cycle 3

1. Cycle 3 tools first: SQLite store, `book_appointment`, `send_sms`. Write the tests first (Red), then the code (Green).
2. Add the `dtmf` branch with a test, so the planned "press 1" is real.
3. Make one live call to settle items 12 and 14 and the `am-ET` provider pair. Update the tags in the same commit.
4. Then interruption (item 1) and latency logging (item 8) as Cycle 4 work.
