# Skill: twilio-gemini-voice

Facts and rules for the Twilio ConversationRelay plus Gemini path. Anything not
confirmed ends with `[TO VERIFY IN LIVE TEST / DOCS]`.

## The path we build

```
Caller -> Twilio number -> <Connect><ConversationRelay url="wss://..."> 
       -> our /ws -> Gemini (text in, text out) -> {"type": "text"} back
```

Twilio does STT, TTS and turn-taking. Our server handles text and tools only.

## TwiML we send (confirmed on the official `<ConversationRelay>` page)

Attributes we use: `url`, `welcomeGreeting`, `voice`, `ttsProvider`,
`transcriptionProvider`, `language`. Nested `<Language code="...">` sets
provider, voice and speech model per language.

- `ttsProvider`: `Google` | `Amazon` | `ElevenLabs` (default ElevenLabs).
- `transcriptionProvider`: `Google` | `Deepgram` (default Deepgram).
- Invalid provider and model pairs stop the socket (error `64101`).
- Amharic `am-ET` as a `<Language>` code, and Amharic TTS through Twilio:
  `[TO VERIFY IN LIVE TEST / DOCS]`.

Build the URL from `PUBLIC_BASE_URL` (or `TWILIO_APP_HOST`). Convert `https` to
`wss`. Never hardcode `NGROK_URL`.

## WebSocket messages from Twilio

| type | Meaning | What we do |
| --- | --- | --- |
| `setup` | Call accepted. Carries `callSid`, `from`, `to`, `customParameters` | Create the session for `callSid`. No reply. Remember `callSid` before any `prompt`. |
| `prompt` | Caller finished speaking. Carries `voicePrompt`, `lang`, `last` | Run one turn, reply with one `text` message and `last: true`. |
| `interrupt` | Caller spoke over the agent | Clear the pending answer for that call. Send nothing. |
| `dtmf` | Keypad digit | Ignore for now. Language choice by keypad: `[TO VERIFY IN LIVE TEST / DOCS]`. |

Our reply shape:

```json
{"type": "text", "token": "short spoken answer", "last": true, "lang": "en-US"}
```

- Send exactly one final message per prompt. Split long answers only if needed.
- Send numbers as words. No markdown, lists, emoji or URLs in `token`.
- `switch language` changes the active STT or TTS language mid-call. Its exact
  message shape: `[TO VERIFY IN LIVE TEST / DOCS]`.

## Turn safety (the caller must never hear silence)

- Wrap the model call in a timeout (`LLM_TIMEOUT_SECONDS`, default 8 s).
- On timeout, provider error, empty text or too many tool rounds: send the
  short fallback sentence for the active language. Always send something.
- Cap tool rounds (`max_tool_rounds`, default 3).
- Tools return a sentence, never an exception. Catch inside the tool.
- On `WebSocketDisconnect`, error or failed setup: remove the session in a
  `finally` block. Confirm `active_count() == 0` in a test.
- `interrupt` must not leave a half-written answer; the next `prompt` starts
  fresh.

## Gemini wrapper rules (`google-genai`)

- Import the SDK inside the client factory, so a missing key or package cannot
  break imports or tests.
- One chat or content history per call, held in the session. Keep it small
  (trim old turns) so latency stays low.
- Register tools from `src/tools.py` schemas. Dispatch by name with a dict.
  An unknown tool returns a sentence, not a crash.
- Model name comes from settings (`GEMINI_MODEL`). The default model name is
  `[TO VERIFY IN LIVE TEST / DOCS]`.
- Never log the API key or the full prompt in production logs.

## Languages

- Language is data: registry entry, greeting, fallback sentence, provider pair,
  voice, spoken-name alias.
- Unknown language: answer in English, say the two supported languages.
- Amharic needs an Amharic-script greeting and an ElevenLabs voice; both are
  `[TO VERIFY IN LIVE TEST / DOCS]`.

## Audio

The ConversationRelay path handles no audio. If the Media Streams path is added
later, use a current resampling library: **`audioop` was removed in Python
3.13, so never use it.**

## Before a live call

- [ ] `python -m pytest -q` green.
- [ ] `PUBLIC_BASE_URL` set to the tunnel or host URL.
- [ ] `/twiml` returns a `wss://` URL with no `ngrok` literal.
- [ ] Twilio number webhook points at `/twiml` (HTTP POST).
- [ ] Greeting, one tool call, one interruption, one hang-up tested.
- [ ] Every `[TO VERIFY]` item from the call recorded in the docs.
