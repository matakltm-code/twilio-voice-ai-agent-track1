# Twilio Voice AI Agent — Track 1

[![CI](https://github.com/matakltm-code/twilio-voice-ai-agent-track1/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/matakltm-code/twilio-voice-ai-agent-track1/actions/workflows/ci.yml)
[![pytest](https://img.shields.io/github/actions/workflow/status/matakltm-code/twilio-voice-ai-agent-track1/ci.yml?branch=main&label=pytest&jobName=pytest)](https://github.com/matakltm-code/twilio-voice-ai-agent-track1/actions/workflows/ci.yml)
[![syntax check](https://img.shields.io/github/actions/workflow/status/matakltm-code/twilio-voice-ai-agent-track1/ci.yml?branch=main&label=syntax%20check&jobName=syntax%20check)](https://github.com/matakltm-code/twilio-voice-ai-agent-track1/actions/workflows/ci.yml)

The first badge is the workflow. The next two are its two jobs. Click a badge
to open the runs.

> 🔥 **URGENT: the real call test is not done.** Before you record the demo,
> [do the live call test](docs/deployment-and-live-testing.md#7-live-call-checklist).
> Write down what you see. Then use
> [the after-call prompt](docs/after-real-call-test-use-this-prompt.md) to apply
> the notes.

A real-time phone voice AI agent for the **Twilio Voice AI Hackathon**,
**Track 1: The Voice AI Agent**. An AI agent that answers a real phone call,
holds a natural conversation, and does real work through tools
(bookings, lookups, dispatch, SMS).

Status: **Cycle 5 code done (tests only).** `src/` holds a working
ConversationRelay server with English and Amharic support, a SQLite booking
store, `check_availability`, `book_appointment` and `send_sms`. Each model call
and each tool call has a time cap, so a slow provider or a hung tool cannot
hold the line. A live phone call is not tested yet, so no real booking, no real
text message and no real Gemini answer has happened.

The audit in [docs/architecture-audit.md](docs/architecture-audit.md) closed the
small gaps: the agent cancels an answer when the caller speaks over it, a keypad
digit picks a language, old call sessions are swept, each turn logs its
seconds, and one model wrapper serves the whole app. The booking tools and the
SMS step are still Cycle 3 work.

## Documentation

Project documents live in [`docs/`](docs):

| Document | What it covers |
| --- | --- |
| [competition-goal.md](docs/competition-goal.md) | Hackathon timeline, prizes, Track 1 goal, submission requirements, judging criteria |
| [project-plan.md](docs/project-plan.md) | Ethiopian business voice agent: target use case, English and Amharic language design, what we take from each reference project, phased roadmap |
| [deployment-and-live-testing.md](docs/deployment-and-live-testing.md) | Container build, host setup, Twilio webhook, the live-call checklist for every open `[TO VERIFY]` item, and demo recording prep |
| [submission-notes.md](docs/submission-notes.md) | Track 1 overview, architecture, what is verified and what is not, and the pre-submission checklist |
| [after-real-call-test-use-this-prompt.md](docs/after-real-call-test-use-this-prompt.md) | The prompt to give a session after a real Twilio call, with slots for the live notes |
| [deployment-and-testing-workflow.md](docs/deployment-and-testing-workflow.md) | One page from start to finish: no browser frontend, how Cloud Run, `/twiml`, `/ws`, Gemini, SQLite and SMS fit, and the call steps to test (tagged unverified) |
| [render-quick-testing.md](docs/render-quick-testing.md) | Render setup for a quick backend test: fields, environment variables, the endpoint checks, the status page, and what only a real call can prove |
| [AGENTS.md](AGENTS.md) | Rules for coding sessions: TDD with `pytest`, read-only paths, secret safety, fact tags |

Target market: Ethiopian businesses. The agent answers in **English and
Amharic**, and the language list is data, so more languages can be added
later. Each call keeps one active language. The caller says "Amharic" or
"English" to switch, and the agent confirms in the new language. The TwiML
lists one `<Language>` element per supported language so Twilio can switch its
speech provider mid-call.

`src/` modules: `main.py` (FastAPI app and WebSocket loop), `relay.py` (relay
messages, language switching and barge-in), `conversation.py` (one turn),
`twiml.py`, `config.py` (environment), `session.py` (per-call state by Call
SID), `store.py` (SQLite bookings), `llm.py` (Gemini wrapper with a timeout),
`languages/` (language registry and spoken text), `tools/` (booking and SMS
tools with a registry). See [docs/project-plan.md](docs/project-plan.md).

## Run the tests

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q
```

GitHub Actions runs a fast syntax check and the same suite on every pushed
branch and on every pull request to `main`: [ci.yml](.github/workflows/ci.yml).
A newer push on a branch cancels the older run; runs on `main` finish. The
suite needs no API key and no phone call.

## Run the server

```
cp .env.example .env      # then fill in the values
.venv/bin/uvicorn src.main:app --reload --port 8000
```

The server needs `PUBLIC_BASE_URL` (or `TWILIO_APP_HOST`) and
`GEMINI_API_KEY`. Point the Twilio number's voice webhook at `POST /twiml`.
Without a key the agent still answers, with a short spoken fallback.

Before a real call, open `/ready` and read the JSON. It lists the settings
that block a call and the ones that only limit it, for example a missing SMS
setup. It shows variable names, never values.

Open `/` in a browser for a small status page: the running state, the business
name, the model, the voice socket URL, the full Twilio webhook URL, active
calls and uptime. `GET /status.json` returns the same facts as JSON, for a
script or a monitor. Both show the readiness blockers and warnings, and both
show setting names only, never a value.

Or run the container (reads `PORT`, default 8000):

```
docker build -t voice-agent .
docker run --rm -p 8000:8000 --env-file .env voice-agent
```

Full deployment, live-test and demo steps:
[docs/deployment-and-live-testing.md](docs/deployment-and-live-testing.md).

Bookings go to `BOOKINGS_DB_PATH` (default `bookings.sqlite3`, gitignored).
The confirmation text message needs `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`
and `TWILIO_PHONE_NUMBER`. Without them the booking is still saved and the
agent says it could not send the text. The text follows the language of the
call: an Amharic call gets an Amharic text from the language registry. The
Amharic wording is new and needs a native check, and no real text has been
sent yet `[TO VERIFY IN LIVE TEST / DOCS]`.

Agents and contributors: read [AGENTS.md](AGENTS.md) first. It holds the TDD
rule, the read-only paths and the secret rules.

The reference summary PDF is in the docs folder:
[TWILIO VOICE AI HACKATHON.pdf](docs/TWILIO%20VOICE%20AI%20HACKATHON.pdf).

## Goal (from the official Devpost page)

Build a real-time, interactive voice AI agent with **ConversationRelay**,
**Agent Connect** (recommended), **Media Streams** or **Elastic SIP Trunking**,
connected to an AI model. Twilio handles speech recognition, text-to-speech
and turn-taking. We decide what the agent says and does.

Idea to try: a hands-free dispatcher, a booking or support hotline, or a
workflow that starts with a phone call.

- Timeline: December 1, 2026 until January 25, 2027 (5:00 PM PT).
- Winners announced: February 19, 2027.
- Source: <https://twilio.devpost.com/>

## Repository layout

```
.
├── .agent/skills/         # skills for coding sessions
├── .github/workflows/     # CI: syntax check and pytest
├── docs/                  # competition goal and project plan
├── src/                   # the voice agent code
│   ├── main.py            # FastAPI app, /, /status.json, /health, /twiml, /ws
│   ├── status_page.py     # the browser status page and its JSON twin
│   ├── relay.py           # ConversationRelay message loop and reply shape
│   ├── conversation.py    # one turn: prompt, model, history, fallback
│   ├── twiml.py           # the <ConversationRelay> TwiML
│   ├── session.py         # per-call state, keyed by Call SID
│   ├── store.py           # SQLite booking store
│   ├── llm.py             # Gemini wrapper, timeout and tool loop
│   ├── config.py          # settings from the environment
│   ├── languages/         # language registry and spoken text rules
│   └── tools/             # business tools: registry, appointments, messaging
├── tests/                 # pytest suite, written before the code
├── reference-projects/    # third-party reference code, read-only
├── AGENTS.md              # rules for every session
├── Dockerfile             # container image, reads PORT
├── requirements.txt
├── .env.example           # names only, no real values
├── LICENSE                # MIT
└── README.md
```

## Reference projects

Two public projects are copied into [`reference-projects/`](reference-projects)
for study. We do not edit them.

For the Gemini examples, only the Python SDK example matters to us. That is the
folder we link and read:
[`reference-projects/gemini-live-api-examples/gemini-live-genai-python-sdk`](reference-projects/gemini-live-api-examples/gemini-live-genai-python-sdk).
The rest of the upstream repository is still in the parent folder,
[`gemini-live-api-examples`](reference-projects/gemini-live-api-examples), as an
unchanged copy.

| Folder | Upstream repository | What we learn from it |
| --- | --- | --- |
| [`gemini-live-genai-python-sdk`](reference-projects/gemini-live-api-examples/gemini-live-genai-python-sdk) | [google-gemini/gemini-live-api-examples](https://github.com/google-gemini/gemini-live-api-examples) | Media Streams path: Gemini Live audio-to-audio, 8 kHz μ-law to PCM conversion, barge-in handling, Cloud Run deployment |
| [`twilio-cr-gemini-python`](reference-projects/twilio-cr-gemini-python) | [rishabkumar7/twilio-cr-gemini-python](https://github.com/rishabkumar7/twilio-cr-gemini-python) | ConversationRelay path: TwiML webhook, WebSocket handler, per-call session state, `tools.py` tool-calling pattern |

**Attribution.** All code inside `reference-projects/` belongs to its upstream
authors and is kept here unchanged for reference only. Neither upstream
repository ships a license file at the time of copying, so check the upstream
terms before you reuse that code in your own project. Our MIT license covers
only the code we write.

## Planned architecture

```
Caller ── PSTN ──> Twilio number
                     │
          ConversationRelay (STT / TTS / turn-taking)
                     │  WebSocket
                     ▼
              FastAPI server (src/)
                     │
                     ▼
              AI model + tools (lookup, booking, SMS)
```

## Submission checklist

- [x] Public repository
- [x] Open source license (MIT) visible at the top of the repo page
- [~] Working voice agent in `src/` (code and tests pass; live call not tested)
- [ ] Text description of the agent
- [ ] YouTube demo under 3 minutes, live call in the first 10–15 seconds
- [ ] Live phone number or outbound call trigger for judges

Full list: [docs/submission-notes.md](docs/submission-notes.md).

## License

MIT. See [LICENSE](LICENSE). The third-party code inside `reference-projects/`
keeps the terms of its upstream repository.
