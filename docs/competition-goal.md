# Competition Goal — Twilio Voice AI Hackathon, Track 1

Sources:
- Official hackathon page: https://twilio.devpost.com/
- Official rules: https://twilio.devpost.com/rules
- Reference summary: `docs/TWILIO VOICE AI HACKATHON.pdf`

## 1. Hackathon timeline

| Milestone | Date |
| --- | --- |
| Hackathon period starts | December 1, 2026, 9:00 AM PT / 12:00 PM ET |
| Submission deadline | January 25, 2027, 5:00 PM PT / 8:00 PM ET |
| Winners announced | February 19, 2027, 2:00 PM PT, by Devpost email |

Selected winners must respond and claim the prize within ten business days, or the prize may be forfeited.

## 2. Prize pool ($30,000 total)

| Prize | Amount | Winners |
| --- | --- | --- |
| Track 1: The Voice AI Agent — 1st Place | $7,500 | 1 |
| Track 1: The Voice AI Agent — 2nd Place | $3,000 | 1 |
| Track 2: The Voice-First NPC — 1st Place | $7,500 | 1 |
| Track 2: The Voice-First NPC — 2nd Place | $3,000 | 1 |
| Honorable Mention | $1,500 each | 6 |

## 3. Track 1 objective

Build a real-time, interactive phone voice AI agent: an AI agent or automated phone hotline that does real work. Connect an AI orchestrator of your choice to a Twilio phone number.

Example uses named on the official page: a hands-free dispatcher, a booking or support hotline, or a workflow that starts with a phone call.

Build with one of these Twilio voice products:
- Conversation Relay
- Agent Connect (recommended)
- Media Streams
- Elastic SIP Trunking

Twilio handles the voice: speech recognition, text-to-speech, and turn-taking on the live call. You bring the AI model and decide what the agent says and does.

## 4. Key submission requirements

1. A **working voice agent** built with Conversation Relay, Agent Connect (recommended), Media Streams, or Elastic SIP Trunking.
2. A **text description**: what the agent does, who it is for, and how it uses Twilio.
3. A **public code repository** on GitHub, GitLab, or Bitbucket with an open source license. The license must show at the top of the repository page.
4. A **demo video under 3 minutes**, public on YouTube. Judges do not have to watch past 3 minutes.
5. **Testing access**: the phone number used in the project so judges can dial in, or a hosted trigger/link to start an outbound call, plus login credentials if the app is behind a login wall.
6. *(Optional)* An architecture write-up that shows how the Twilio voice stack connects to the AI backend and tools.

Video tips from the official page:
- Show a live call working in the first 10 to 15 seconds.
- Write a short script before you record.
- Cut setup, loading screens, and dead air.
- Save your team story for the written description.

## 5. Judging criteria

- **Technological Implementation** — Does it use Twilio Conversation Relay, Agent Connect, Media Streams or Elastic SIP? Does it handle real-time speech, interruptions and latency? Is the code a working, non-trivial implementation? Does it integrate an AI model to power the voice interaction?
- **Design** — Does the call feel natural to a real caller? Is the voice experience complete and coherent, with clear turn-taking, a fitting voice, and graceful error handling, and not just a technical proof of concept?
- **Potential Impact** — Does it solve a real problem for a specific audience, or create a memorable experience people want to call back? Does the demo show that the agent delivers on that promise?
- **Innovation/Idea** — How creative and original is the concept? Does it go beyond a standard support bot or a basic chatbot on a phone line, and stand apart from existing voice agents?
- **Presentation** — Does the video show a live call working end to end? Does it clearly explain what the agent does, who it is for, and how Twilio powers it? Is the overall presentation easy to follow?

## 6. How the reference repositories help

- `reference-projects/twilio-cr-gemini-python` — ConversationRelay path: TwiML `/twiml` webhook, `/ws` WebSocket handler, per-call session state keyed by Call SID, clean teardown on hang-up, and a `tools.py` tool-calling pattern.
- `reference-projects/gemini-live-api-examples` — Media Streams path with Gemini Live: native audio-to-audio streaming, sample-rate conversion between 8 kHz G.711 μ-law telephony audio and PCM (16 kHz input / 24 kHz output), barge-in handling, and Cloud Run container deployment.
