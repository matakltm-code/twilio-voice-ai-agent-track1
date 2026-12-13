# Deployment and live testing

How to put this server on a public HTTPS host and check every unverified
Twilio and provider detail on one real call.

**Status:** no live call has run yet. Tests pass without a key, a network or a
phone. Every item marked `[TO VERIFY IN LIVE TEST / DOCS]` in the code or in
the docs is still open. Record the result of each one in section 7.

---

## 1. What you need

- A Twilio account with Voice, and one phone number that can receive calls.
- A Gemini API key.
- A public HTTPS host that keeps a WebSocket open for the whole call. The
  `Dockerfile` runs on any container host.
- The Twilio account SID and auth token, and a Twilio sender number for the
  booking text message.

## 2. Environment variables

Set these on the host, or in a local `.env` file (gitignored). Names only here;
never put a real value in the repository.

| Name | Needed | Meaning |
| --- | --- | --- |
| `PUBLIC_BASE_URL` | yes | Public HTTPS URL of this server. `https` becomes `wss` for the socket. |
| `GEMINI_API_KEY` | yes | Gemini key. Without it the agent answers with the spoken fallback. |
| `TWILIO_ACCOUNT_SID` | for SMS | Twilio account SID. |
| `TWILIO_AUTH_TOKEN` | for SMS | Twilio auth token. Keep it secret. |
| `TWILIO_PHONE_NUMBER` | for SMS | The Twilio sender number, in `+` form. |
| `BUSINESS_NAME` | no | Spoken business name. Default `Habesha Services`. |
| `GEMINI_MODEL` | no | Model name. Default `gemini-2.5-flash` `[TO VERIFY IN LIVE TEST / DOCS]`. |
| `LLM_TIMEOUT_SECONDS` | no | Cap for one model answer. Default `8`. |
| `TOOL_TIMEOUT_SECONDS` | no | Cap for one tool call. Default `5`. |
| `SESSION_MAX_AGE_SECONDS` | no | Drop an idle call session after this. Default `3600`. |
| `BOOKINGS_DB_PATH` | no | SQLite file for bookings. Default `bookings.sqlite3`. |
| `HOST` | no | Listen address. Default `0.0.0.0`. |
| `PORT` | no | Listen port. Default `8000`. Container hosts set it. |

A missing key never crashes the app. The caller hears a short fallback
sentence in the active language.

## 3. Check the server locally

```
cp .env.example .env          # fill in PUBLIC_BASE_URL and GEMINI_API_KEY
.venv/bin/python -m pytest -q
.venv/bin/uvicorn src.main:app --port 8000
```

Then check the paths:

```
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/ready
curl -s http://127.0.0.1:8000/status.json
curl -s -X POST http://127.0.0.1:8000/twiml
```

`/health` must return `{"status":"ok",...}`. `/twiml` must return XML with a
`wss://` URL and no `ngrok` literal. `/ready` must say `"ready": true`; when it
does not, one line names the missing setting, for example `gemini_key`.

Open `http://127.0.0.1:8000/` in a browser to read the same facts as a page:
the state, the voice socket URL, the Twilio webhook URL, active calls and
uptime. `/status.json` returns those facts as JSON. Both show setting names
only, never a value.

For a rehearsal from a laptop, expose port 8000 with a tunnel, then set
`PUBLIC_BASE_URL` to the tunnel's HTTPS URL and restart the server. The URL in
`/twiml` must change with it.

## 4. Build and run the container

```
docker build -t voice-agent .
docker run --rm -p 8000:8000 --env-file .env voice-agent
```

The image runs as a normal user, reads `PORT` (default 8000) and listens on
`HOST` (default `0.0.0.0`). It does not contain a `.env` file, the tests, the
docs or `reference-projects/`; `.dockerignore` keeps them out.

The container's own disk is lost when the instance restarts. For the demo that
is acceptable: a booking can disappear after a restart. For a lasting record,
mount a volume and point `BOOKINGS_DB_PATH` at it, or use a managed database.

## 5. Deploy to a host

Cloud Run example, with the key in Secret Manager:

```
gcloud run deploy voice-agent \
  --source . \
  --region europe-west1 \
  --allow-unauthenticated \
  --port 8080 \
  --set-env-vars PUBLIC_BASE_URL=https://<service-url>,BUSINESS_NAME=<name> \
  --set-secrets GEMINI_API_KEY=gemini-api-key:latest

gcloud run services describe voice-agent --format='value(status.url)'
```

1. Deploy first with a placeholder `PUBLIC_BASE_URL`, read the service URL,
   then deploy again with the real URL. `/twiml` needs it.
2. Put every secret in the host's secret store, not in a build argument, an
   image layer or the repository.
3. Keep the request timeout long enough for a whole call. Whether the chosen
   host holds a WebSocket for a full conversation, and what its timeout is,
   is `[TO VERIFY IN LIVE TEST / DOCS]` for this deployment.
4. After the first deploy, open `https://<service-url>/health` and
   `https://<service-url>/ready`. Fix every blocker before you touch the
   Twilio number.
5. Open `https://<service-url>/` to see the status page, and
   `https://<service-url>/status.json` for the same facts as JSON. Copy the
   `webhook_url` value into the Twilio console, so the host cannot differ.

A Render walkthrough of these checks is in
[render-quick-testing.md](render-quick-testing.md).

## 6. Point the Twilio number at the server

1. In the Twilio Console, open **Phone Numbers → Manage → Active numbers** and
   pick the number.
2. Under **Voice configuration**, set **A call comes in** to **Webhook**,
   `https://<your-host>/twiml`, method `POST`.
3. Save, then call the number from a mobile phone.
4. The greeting must start within two seconds. If the call ends at once, read
   the server log: a bad provider and model pair stops the socket
   `[TO VERIFY IN LIVE TEST / DOCS]`.

The WebSocket URL is not entered in the console. The server builds it from
`PUBLIC_BASE_URL` and returns it inside the TwiML on `/twiml`.

## 7. Live call checklist

One call per line unless the line says otherwise. Write the date and the result
next to each item, then remove the matching tag from the code or doc in the
same commit.

| # | Item | How to check | Expected |
| --- | --- | --- | --- |
| 1 | The call connects at all | Call the number | Greeting plays; no immediate hang-up |
| 2 | `dtmfDetection` attribute on `<ConversationRelay>` | Greeting says "press 1"; press `1` | Call switches to Amharic; log shows a `dtmf` message `[TO VERIFY IN LIVE TEST / DOCS]` |
| 3 | `dtmf` message type and `digit` field | Same key press, read the log | A `dtmf` message with a digit arrives |
| 4 | `switchLanguage` message shape | Say "Amharic" | Twilio accepts the message; the next answer is Amharic `[TO VERIFY IN LIVE TEST / DOCS]` |
| 5 | `am-ET` as a `<Language code>` | Read `/twiml`, then call | Twilio accepts the nested element; no error `64101` `[TO VERIFY IN LIVE TEST / DOCS]` |
| 6 | ElevenLabs Amharic voice with Amharic script | Ask a question in Amharic | Natural Amharic speech, not silence or a wrong voice `[TO VERIFY IN LIVE TEST / DOCS]` |
| 7 | Amharic STT on 8 kHz phone audio | Speak an Amharic booking request | Transcript in the log is usable `[TO VERIFY IN LIVE TEST / DOCS]` |
| 8 | `nova-3` as the Deepgram speech model | Read `/twiml`; call | Socket accepts the model name `[TO VERIFY IN LIVE TEST / DOCS]` |
| 9 | Gemini model name | Ask one question | A spoken answer, not the fallback `[TO VERIFY IN LIVE TEST / DOCS]` |
| 10 | Booking flow | "Book two people at eleven tomorrow" | Free times read back, slot booked, confirmation spoken |
| 11 | SMS path and fields | Same call, give a mobile number | One text arrives in the call's language `[TO VERIFY IN LIVE TEST / DOCS]` |
| 12 | Interruption | Speak over a long answer | Answer stops; next answer is fresh and complete |
| 13 | Slow or hung tool | Set `TOOL_TIMEOUT_SECONDS=2`, restart the server, then run the lock script in section 7a and ask the agent to book a free time | Caller hears the short apology in about two seconds, never silence; the log shows `hit the 2.0s cap` |
| 14 | Hang-up cleanup | Hang up; open `/health` and read the log | Session removed; no error traceback |
| 15 | Latency | Read `turn_seconds` lines for ten turns | Median under two seconds |

For items 2, 3, 4, 5, 6, 7, 8, 9 and 11, also confirm the answer on the official
Twilio page for `<ConversationRelay>`:
<https://www.twilio.com/docs/voice/conversationrelay/conversationrelay-noun>.

### 7a. Hold the booking file to test the tool cap

The booking tool waits for a write lock on the SQLite file. Hold that lock in a
second shell, so the tool becomes slow on purpose:

```
.venv/bin/python - <<'PY'
import sqlite3, time
conn = sqlite3.connect("bookings.sqlite3", timeout=1)
conn.execute("BEGIN IMMEDIATE")
print("lock held for 60 s")
time.sleep(60)
PY
```

While the lock is held, ask the agent to book a free time. The caller must hear
the short apology after `TOOL_TIMEOUT_SECONDS`, and the log must show
`hit the 2.0s cap`. The booking must then fail cleanly when the slot is asked
for again; it must not appear in the file. Stop the lock script with `Ctrl+C`
before the next test.

An error in a tool is a separate case: the registry turns it into a short
apology at once, so the caller never waits for the cap.

## 8. Demo recording prep

The demo must be under three minutes and must show a live call in the first
10–15 seconds.

**Before you record**

- [ ] `python -m pytest -q` is green, and the deployed commit is the one you
      tested.
- [ ] `PUBLIC_BASE_URL` and the Twilio webhook point at the same host.
- [ ] One test call works end to end, in English and in Amharic.
- [ ] One test text message arrives.
- [ ] The booking database is empty, so the demo slot is free.
- [ ] Phone volume is up, the room is quiet and the screen shows the server log
      with the `turn_seconds` lines.
- [ ] No secret, no `.env` file and no API key is visible on screen.

**Storyboard (about two minutes thirty)**

| Time | Shot | Line to say |
| --- | --- | --- |
| 0:00–0:10 | Phone on screen, dial the number | "This is one phone number for a small business in Addis. Watch it answer." |
| 0:10–0:40 | Live call, English booking | "I ask for two people. The agent checks real free times and reads them back." |
| 0:40–1:05 | Live call, confirm and SMS | "The booking is saved. The text arrives here, on camera." |
| 1:05–1:35 | Say "Amharic" or press 1 | "The same call switches language. No restart, no second number." |
| 1:35–2:05 | Amharic answer and booking | Show the Amharic answer and the Amharic text. |
| 2:05–2:25 | Talk over the agent | "If I interrupt, it stops and listens." |
| 2:25–2:45 | Architecture slide and close | "Twilio ConversationRelay for speech, our FastAPI server for tools, Gemini for answers." |

Recording tips:

- Show the live call first. Do not open with slides.
- Keep one continuous take for the call; a cut in the middle looks staged.
- Have a second, already recorded take ready in case the network drops.
- Say the business value once: every call answered, in the caller's language,
  with a real booking and a real text.

## 9. If something fails

| Symptom | Check first |
| --- | --- |
| Call ends at once | `/twiml` XML, provider and model pair, log error `64101` |
| Caller hears silence | Server log, `GEMINI_API_KEY`, network from host to Gemini |
| Answer is always the fallback | Model name, key quota, `LLM_TIMEOUT_SECONDS` |
| Tool answer is always the apology | `TOOL_TIMEOUT_SECONDS`, database path, log warning |
| No text message | The three `TWILIO_*` values, sender number rights, number form (`+`) |
| Booking lost after a restart | Container disk is temporary; mount a volume for `BOOKINGS_DB_PATH` |

To roll back, redeploy the previous image revision and test `/health` and
`/twiml` again before you call the number.
