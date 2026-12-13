# Submission notes — Track 1: The Voice AI Agent

What the agent does, how the parts connect, and what is still open before we
submit. No live call has run yet, so every platform claim below keeps its
`[TO VERIFY IN LIVE TEST / DOCS]` tag until a real call confirms it.

## 1. What the agent does

A caller dials one phone number for a small business in Ethiopia and talks in
**English** or **Amharic**. The agent answers, finds a free appointment time,
books it, reads the details back, and sends a confirmation text message. It
works on any phone, with no app and no smartphone.

| Business problem | What the agent does |
| --- | --- |
| The line is busy, after hours, or the one person with the schedule is away | Answers every call in the caller's language |
| "When are you free?" | `check_availability` reads real free times from the booking store |
| "Book me for two at eleven" | `book_appointment` saves the slot, then `send_sms` confirms it |

Language is data, not code: one entry in `src/languages/__init__.py` adds a
greeting, a fallback sentence, a spoken-name alias, a voice and a provider
pair. Adding Oromo or Tigrinya later needs no change to the call flow.

## 2. How the parts connect

```
Caller ── PSTN ──> Twilio number
                     │
        ConversationRelay: speech to text, text to speech, turn-taking
                     │  wss://<host>/ws
                     ▼
        FastAPI server (src/)
          /twiml    → TwiML with the socket URL and one <Language> per language
          /ws       → one call session per Call SID
          /health   → process is up
          /ready    → what is missing before a real call
                     │
                     ▼
        Gemini (text in, text out) ── tools ──> SQLite bookings + Twilio SMS
```

| Layer | File | Job |
| --- | --- | --- |
| Transport | `src/main.py` | FastAPI routes, the socket handler, the model wrapper |
| Protocol | `src/relay.py` | `setup`, `prompt`, `interrupt`, `dtmf`; reply shape; barge-in |
| One turn | `src/conversation.py` | Prompt, model call, history, spoken fallback |
| Model | `src/llm.py` | Gemini wrapper, model timeout, tool rounds, tool timeout |
| Words | `src/languages/` | Registry, greeting, fallback, system prompt, SMS text |
| Tools | `src/tools/` | `check_availability`, `book_appointment`, `send_sms` |
| Data | `src/store.py` | SQLite booking rows that survive a restart |
| Check | `src/readiness.py` | Blockers and warnings for a deployment |

Twilio does the speech work. Our server handles text and real actions only, so
there is no audio code in this project and no `audioop` use.

## 3. Languages

| Code | Label | TTS provider and voice | STT provider and model |
| --- | --- | --- | --- |
| `en-US` | English | ElevenLabs, `21m00Tcm4TlvDq8ikWAM` | Deepgram, `nova-3` |
| `am-ET` | Amharic | ElevenLabs, `21m00Tcm4TlvDq8ikWAM` `[TO VERIFY IN LIVE TEST / DOCS]` | Deepgram, `nova-3` `[TO VERIFY IN LIVE TEST / DOCS]` |

The caller changes language by name ("Amharic") or by keypad digit. The exact
`switchLanguage` message shape and the `dtmf` message fields are
`[TO VERIFY IN LIVE TEST / DOCS]`.

## 4. What is verified today

| Claim | How it is verified |
| --- | --- |
| Every turn returns a spoken sentence; no path is silent | `tests/test_conversation.py`, `tests/test_relay.py`, `tests/test_main.py` |
| A slow model returns the fallback inside the cap | `tests/test_llm.py` |
| A hung tool returns a short apology inside the cap | `tests/test_llm.py` |
| A booking saves one row and sends one text | `tests/test_llm.py`, `tests/test_tools.py` |
| A keypad digit or a spoken name switches language | `tests/test_relay.py`, `tests/test_languages.py` |
| The socket URL is built from `PUBLIC_BASE_URL` and is `wss://` | `tests/test_twiml.py` |
| The readiness report never prints a secret value | `tests/test_readiness.py` |
| A real Twilio call, a real Gemini answer, a real text message, a real Amharic voice | **Not tested.** No live call has run. `[TO VERIFY IN LIVE TEST / DOCS]` |

The suite needs no network, no API key and no phone. GitHub Actions runs the
same suite and a syntax check on every push.

## 5. Before we submit

Copy this list into the issue tracker and tick it on the day we submit.

- [x] Public repository
- [x] MIT license visible at the top of the repository page
- [x] Tests and CI green on `main`
- [x] No secret, `.env` file or key in the repository
- [ ] Live phone number for judges, or a working outbound call trigger
- [ ] One live call that completes a booking and delivers the text message
- [ ] Every `[TO VERIFY IN LIVE TEST / DOCS]` item checked and tagged with its
      result in the same commit
- [ ] Text description of the agent on the submission page
- [ ] YouTube demo under three minutes, with a live call in the first 10–15
      seconds
- [ ] Demo link opens without sign-in

The live checklist and the demo storyboard are in
[deployment-and-live-testing.md](deployment-and-live-testing.md). Do not fill
in a result there until someone has heard it on a real call.

## 6. Demo in one look

The demo must be under three minutes and must show a live call first.

| Time | What the viewer sees |
| --- | --- |
| 0:00–0:10 | A phone dials the number |
| 0:10–0:40 | English booking; free times are read back |
| 0:40–1:05 | Booking is saved; the text arrives on camera |
| 1:05–1:35 | Caller says "Amharic" or presses 1 |
| 1:35–2:05 | Amharic answer and Amharic text |
| 2:05–2:25 | Caller talks over the agent; it stops and listens |
| 2:25–2:45 | Architecture slide and close |

## 7. Limits we state openly

- No live Twilio call, no real Gemini request and no real SMS have run in this
  environment. Every provider detail is therefore still tagged.
- Amharic wording in the SMS template needs a native speaker's check.
- A tool that hangs keeps its worker thread alive after the spoken apology,
  because Python cannot kill a thread. The caller still hears an answer.
- Bookings live in one SQLite file on one instance. A container restart without
  a mounted volume loses them.
