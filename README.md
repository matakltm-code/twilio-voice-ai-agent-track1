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

The reference summary PDF (`TWILIO VOICE AI HACKATHON.pdf`) is not in this
repository yet. It will be added to `docs/` before submission.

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
├── docs/          # competition goal
├── src/           # the voice agent code (empty for now)
├── LICENSE        # MIT
└── README.md
```

## Reference projects

We study two public repositories and link them here. Their code is **not**
included in this repository. Both are third-party work with their own authors
and terms, and neither one currently ships a license file.

| Upstream repository | What we learn from it |
| --- | --- |
| [google-gemini/gemini-live-api-examples](https://github.com/google-gemini/gemini-live-api-examples) | Media Streams path: Gemini Live audio-to-audio, 8 kHz μ-law to PCM conversion, barge-in handling, Cloud Run deployment |
| [rishabkumar7/twilio-cr-gemini-python](https://github.com/rishabkumar7/twilio-cr-gemini-python) | ConversationRelay path: TwiML webhook, WebSocket handler, per-call session state, `tools.py` tool-calling pattern |

I keep local read-only clones in a `reference-projects/` folder on my machine.
Git does not track that folder.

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

MIT. See [LICENSE](LICENSE).
