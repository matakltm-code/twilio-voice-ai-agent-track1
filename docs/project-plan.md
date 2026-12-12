# Project Plan — Ethiopian Business Voice AI Agent (Track 1)

Status: cycles 1, 2 and the Cycle 3 code are in `src/` and the module layout
below is in place. The relay loop, spoken text rules and the tool registry match
this plan. English and Amharic are live in the registry, one `<Language>`
element per language is in the TwiML, and a caller can switch language by name
or by keypad digit. Cycle 3 added a SQLite booking store (`src/store.py`) and
the tools `check_availability`, `book_appointment` and `send_sms`. Every
language switch message shape, the `dtmf` message shape and the real text
message are still `[TO VERIFY IN LIVE TEST / DOCS]`.

Scope of this document: the target use case, the multilingual design, what we
take from the two reference projects, and the phased roadmap.

Rules for this project:

- We do not edit anything inside `reference-projects/`.
- We do not edit `docs/TWILIO VOICE AI HACKATHON.pdf`.
- Any platform detail we have not confirmed is marked
  `[TO VERIFY IN LIVE TEST / DOCS]`. We do not guess.

---

## 1. Target use case and business value

### 1.1 The caller we serve

A small or medium business in Ethiopia that takes phone calls all day and loses
calls when the line is busy, after hours, or when the one person who knows the
schedule is away.

### 1.2 The agent we build

One phone number that answers, speaks the caller's language, and finishes a
real task:

| Use case | What the agent does | Tools it needs |
| --- | --- | --- |
| Appointment / service booking | Finds a free slot, books it, confirms aloud, sends an SMS | `check_availability`, `book_appointment`, `send_sms` |
| Order or spare-parts inquiry | Looks up a part or product, tells the price and stock, opens a request | `find_item`, `check_stock`, `create_request` |
| Support and dispatch intake | Takes the problem, the address and a callback number, opens a ticket | `create_ticket`, `find_nearest_branch`, `send_sms` |

The first build targets **appointment booking for a service business**. It is
the shortest path to a visible result on a live call, and it shows all three
parts judges score: a real tool call, a real confirmation, and a real SMS.

### 1.3 How this scores

- **Technological Implementation** — Twilio ConversationRelay does the speech
  work; our FastAPI server keeps one AI session per call, keyed by Call SID,
  and calls real tools. Turn-taking, interruption and per-call state are
  handled, not faked.
- **Design** — the agent greets in the caller's language, reads back the
  booking before it saves it, and says a clear sentence when a tool fails. The
  caller never hears a stack trace or silence.
- **Potential Impact** — one number, low cost, works on any phone, no app and
  no smartphone needed. Ethiopian businesses can answer every call, in Amharic
  or English, with the same small setup.
- **Innovation** — a bilingual agent that switches language mid-call and writes
  a real booking plus an SMS confirmation. That is more than a support chatbot
  on a phone line.

---

## 2. Multilingual strategy (English, Amharic, extensible)

### 2.1 Design rule

Language is **data, not code**. One registry file lists every supported
language. Adding a language means adding one entry, not editing the call flow.

Planned entry shape (`src/languages.py`):

```
LANGUAGES = {
    "en-US": {
        "label": "English",
        "greeting": "Hello, thank you for calling. How can I help you?",
        "tts_provider": "...",
        "voice": "...",
        "transcription_provider": "...",
        "speech_model": "...",
        "prompt_language_name": "English",
    },
    "am-ET": {
        "label": "Amharic",
        "greeting": "...",   # written in Amharic script
        ...
    },
}
```

### 2.2 What Twilio confirms today

Confirmed on the Twilio `<ConversationRelay>` reference page
(<https://www.twilio.com/docs/voice/conversationrelay/conversationrelay-noun>):

- `language` sets STT and TTS together. Default is `en-US`.
- `ttsLanguage` and `transcriptionLanguage` override `language`.
- `ttsProvider` choices: `Google`, `Amazon`, `ElevenLabs`. Default is
  `ElevenLabs`.
- `transcriptionProvider` choices: `Google`, `Deepgram`. Default is `Deepgram`.
- The nested `<Language code="...">` element sets provider, voice and speech
  model **per language**, so one call can serve several languages.
- A `switch language` WebSocket message changes the active STT or TTS language
  during the call. A `lang` field on the text token message sets the TTS
  language for that answer.
- Automatic detection (`code="multi"`) requires `transcriptionProvider=Deepgram`
  **and** `ttsProvider=ElevenLabs`. Any other pair fails and ends the session.
  In `multi` mode the `lang` field holds only the primary tag, for example
  `en`, not `en-US`.
- Invalid provider and model pairs stop the WebSocket from connecting (error
  `64101`).

On the provider side:

- ElevenLabs states that the Eleven v4 model supports 90+ languages
  **including Amharic (`am`)**:
  <https://elevenlabs.io/docs/overview/capabilities/text-to-speech/eleven-v4>.
- Deepgram lists Amharic (`am`) for `nova-3` on its models page:
  <https://developers.deepgram.com/docs/models-languages-overview>.
- Google Cloud Speech-to-Text lists Amharic (Ethiopia) `am-ET` for the `chirp`
  models:
  <https://docs.cloud.google.com/speech-to-text/docs/speech-to-text-supported-languages>.

### 2.3 What we still must check

| Question | Why it matters | Status |
| --- | --- | --- |
| Does ConversationRelay accept `am-ET` as a `<Language code>` and pass it to ElevenLabs TTS? | The whole Amharic voice path depends on it | `[TO VERIFY IN LIVE TEST / DOCS]` |
| Does ElevenLabs speak Amharic through ConversationRelay with an Amharic-script text token? | Script and voice must match | `[TO VERIFY IN LIVE TEST / DOCS]` |
| Is Amharic inside Deepgram's multilingual model used by CR `multi` mode? | Decides if auto-detection can cover Amharic | `[TO VERIFY IN LIVE TEST / DOCS]` — assume **no** until proven |
| Does `transcriptionProvider=Deepgram` with Amharic give usable transcripts on 8 kHz phone audio? | Quality of every Amharic turn | `[TO VERIFY IN LIVE TEST / DOCS]` |
| Does `transcriptionProvider=Google` with `am-ET` work in CR? | Fallback STT option | `[TO VERIFY IN LIVE TEST / DOCS]` |
| Is any Amharic voice offered by Google or Amazon TTS through Twilio? | Limits provider choice | `[TO VERIFY IN LIVE TEST / DOCS]` — Google's public voice list shows no Amharic entry, so assume no |

### 2.4 Language flow we plan

1. **Greeting.** TwiML greets in English and offers Amharic in one sentence,
   for example "Hello. For Amharic, press 1 or say Amharic." DTMF is available
   through `dtmfDetection` on `<ConversationRelay>`.
   `[TO VERIFY IN LIVE TEST / DOCS]` — confirm DTMF events and the exact
   attribute spelling on a live call.
2. **Selection.** Two paths:
   - **Manual:** caller presses 1 or says the language name. We send a
     `switch language` message and reply in the new language.
   - **Automatic (optional):** if `multi` proves to work for both languages, we
     read the `lang` field on each `prompt` message and follow the caller. If
     Amharic is not in `multi`, we keep manual selection and mark Amharic as a
     fixed `<Language>` entry.
3. **Per-turn check.** Each `prompt` message carries `lang`. The app keeps
   `session.language`. If the detected tag differs from the session language
   for two turns in a row, the app switches and confirms in the new language.
4. **Prompt formatting.** The system prompt names the active language and says:
   answer only in that language, keep sentences short, say numbers as words,
   no lists, no emoji, no markdown. Tool results come back as plain text and
   the model speaks them.
5. **Fallback.**
   - Tool fails or times out: the agent says one short sentence in the active
     language and offers a callback, then calls `create_callback`.
   - STT returns empty text twice: the agent asks the caller to repeat once,
     then offers DTMF or a human transfer.
   - TTS or STT provider error: `<Failover>` is planned with a backup provider
     per language, selected only from provider pairs we confirmed.
   - Unknown or unsupported language: the agent answers in English and says
     which two languages it speaks.

### 2.5 Extensibility

To add Oromo, Tigrinya, Arabic or French later:

1. Add an entry in `LANGUAGES` with code, label, greeting, fallback, repeat,
   switch sentences, voice, provider and model. The TwiML builder adds the
   matching `<Language>` element by itself.
2. Add a spoken-name alias in `SPOKEN_ALIASES`.

No change to the call flow, the session handling, or the tools. A test adds a
made-up language (`fr-FR`) through the registry and checks prompts, TwiML and
sessions without touching `src/`.

---

## 3. What we take from each reference project

Planned `src/` modules. Names only; code comes in the next cycles.

| Planned module | From `twilio-cr-gemini-python` | From `gemini-live-genai-python-sdk` |
| --- | --- | --- |
| `src/main.py` — FastAPI app | `@app.post("/twiml")` returning TwiML, `@app.websocket("/ws")` handler, `uvicorn.run` entry point | `/twilio/inbound` and `/twilio/outbound` endpoint pattern, `TWILIO_APP_HOST` config style, `/twilio/stream` websocket route naming |
| `src/twiml.py` — TwiML builder | The `<Connect><ConversationRelay url=... welcomeGreeting=... ttsProvider=... voice=...>` string built from settings | `<Connect><Stream url=...>` shape kept as the documented alternative path |
| `src/session.py` — per-call state | `call_sid` read from the `setup` message, `sessions[call_sid]` dict, cleanup on `WebSocketDisconnect` | `stream_sid` and `call_sid` captured from the Twilio `start` event, plus handler cleanup in `finally` |
| `src/llm.py` — model session | `client.chats.create(model=..., config=types.GenerateContentConfig(system_instruction=..., tools=[...]))`, one chat per call so history is automatic | `genai.Client(api_key=..., http_options={"api_version": "v1beta"})`, async session loop, `session.send_tool_response` for function results |
| `src/relay.py` — message loop | Switch on `message["type"]`: `setup`, `prompt`, `interrupt`; reply with `{"type": "text", "token": ..., "last": true}` | Event-queue pattern that yields typed events (`user`, `gemini`, `tool_call`, `interrupted`, `turn_complete`) to the transport layer |
| `src/tools.py` — business tools | Simple module of plain Python functions with docstrings that the model reads; `get_store_hours` is the model to copy; alias table plus "not found" replies | `tools=[...]` registration plus `tool_mapping` name-to-function dict, existence check, exception turned into an error result string |
| `src/prompts.py` — voice prompt rules | System prompt rules: short answers, numbers as words, no special characters, never guess data | System instruction sent as `types.Content(parts=[types.Part(text=...)])` |
| `src/languages.py` — language registry | `WELCOME_GREETING` as a config constant | `speech_config` / voice selection as a config object rather than a literal |
| `src/audio.py` — only for the Media Streams path | Not used; CR does the audio work | `audioop` μ-law to PCM and PCM to μ-law conversion, two-step resampling 24 kHz → 16 kHz → 8 kHz, 160-byte frame buffer, `{"event": "clear"}` on interruption |
| `src/live_agent.py` — optional second path | Not used | `GeminiLive` wrapper: `client.aio.live.connect`, three send tasks plus a receive task, `response_modalities=[AUDIO]`, barge-in callback |
| `deploy/` and docs | `.env` with `GOOGLE_API_KEY` and the server URL variable, ngrok for local call testing | `deployment_cloud_run.md`: Cloud Run deploy, Secret Manager for keys, `Dockerfile`, `TWILIO_APP_HOST` update |

### 3.1 Path we choose first

**Inbound call → ConversationRelay → our WebSocket → Gemini → text back to
Twilio.** Reason: Twilio does STT, TTS and turn-taking, so our server only
handles text. That gives the shortest build and the cleanest multilingual
control (`<Language>`, `switch language`, `lang` on each token).

The Media Streams + Gemini Live path stays as the second option. We take from
it only the deployment guide and the audio conversion code if we need
audio-to-audio latency later.

### 3.2 Deliberate differences from the references

- The reference CR app reads `NGROK_URL` and builds `wss://...` only. We will
  accept a full public URL variable so the same code works on Cloud Run.
- The reference CR app keys sessions by Call SID but drops the model call
  result if the socket closes mid-turn. We will always reply within a timeout
  so a caller never hears silence.
- The reference CR app handles `interrupt` with a print only. We will clear the
  pending answer for that call.
- The reference app hard-codes one language. We will keep language in session
  state and in the TwiML `<Language>` elements.

---

## 4. Phased roadmap

Each cycle ends with a check we can show.

| Cycle | Goal | Output | Done when |
| --- | --- | --- | --- |
| 0 | Plan and verify | This document; live-call verification of the Amharic provider pair | Every `[TO VERIFY]` item is either confirmed or dropped from the design |
| 1 | Core inbound call | `src/main.py`, `src/twiml.py`, `src/session.py`, `src/llm.py`, `src/prompts.py`, `src/tools.py` with one tool | A real call: greeting, one question, one tool call, spoken answer, clean hang-up |
| 2 | Multilingual | `src/languages.py`, `<Language>` elements, `switch language`, Amharic greeting and answers, fallback sentences | A call in English and a call in Amharic, plus one mid-call switch |
| 3 | Business depth | Booking store (SQLite), `check_availability`, `book_appointment`, `create_ticket`, `send_sms` via Twilio SMS | Caller books a real slot; the SMS arrives; the row is in the database |
| 4 | Call quality | Turn detection settings, interruption handling, timeouts, error sentences, latency log per turn | Median answer start under two seconds on a test call set; no silent turn in ten test calls |
| 5 | Ship and demo | Deploy to a public host, Twilio number pointed at it, README run steps, under-3-minute YouTube demo with a live call in the first 10–15 seconds | A judge can dial the number and complete a booking |

### 4.1 Open items to settle in Cycle 0

1. Choose the TTS provider pair for Amharic after a live test. ElevenLabs is
   the only provider with a confirmed Amharic language claim.
2. Decide manual language choice versus `multi` auto-detection for Amharic.
3. Confirm the Gemini model name and the speech config for the chosen language.
4. Confirm the cloud host (Cloud Run is documented in the reference repo; any
   host that supports WebSockets works).
5. Confirm the phone number and the outbound trigger for judges.

---

## 5. Guardrails for all cycles

- Never edit `reference-projects/`.
- Never commit secrets. Keys stay in `.env` locally and in the host's secret
  store in production. `.env.example` lists names only.
- The agent must never invent business data. If a tool has no answer, the agent
  says so and offers a callback.
- Every platform claim in a document needs one of: our own live test, the
  reference code, or an official docs page. Otherwise it carries
  `[TO VERIFY IN LIVE TEST / DOCS]`.
