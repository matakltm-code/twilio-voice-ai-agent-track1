# Twilio Voice AI Agent — Track 1

A real-time phone voice AI agent for the **Twilio Voice AI Hackathon**,
**Track 1: The Voice AI Agent**. An AI agent that answers a real phone call,
holds a natural conversation, and does real work through tools
(bookings, lookups, dispatch, SMS).

Status: **scaffolding only.** `src/` is empty. The app code is not written yet.

## Documentation

Project documents live in [`docs/`](docs):

| Document | What it covers |
| --- | --- |
| [competition-goal.md](docs/competition-goal.md) | Hackathon timeline, prizes, Track 1 goal, submission requirements, judging criteria |
| [project-plan.md](docs/project-plan.md) | Ethiopian business voice agent: target use case, English and Amharic language design, what we take from each reference project, phased roadmap |

Target market: Ethiopian businesses. The agent answers in **English and
Amharic**, and the language list is data, so more languages can be added
later. Planned `src/` modules: `main.py` (FastAPI app), `twiml.py`,
`session.py` (per-call state by Call SID), `llm.py`, `relay.py` (WebSocket
messages), `tools.py` (booking, lookup, SMS), `prompts.py` and
`languages.py`. See [docs/project-plan.md](docs/project-plan.md).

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
├── docs/                  # competition goal
├── src/                   # the voice agent code (empty for now)
├── reference-projects/    # third-party reference code, read-only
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
- [ ] Working voice agent in `src/`
- [ ] Text description of the agent
- [ ] YouTube demo under 3 minutes, live call in the first 10–15 seconds
- [ ] Live phone number or outbound call trigger for judges

## License

MIT. See [LICENSE](LICENSE). The third-party code inside `reference-projects/`
keeps the terms of its upstream repository.
