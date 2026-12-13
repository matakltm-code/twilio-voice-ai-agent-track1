# Quick backend test on Render

How we put the voice server on Render and checked the backend endpoints from a
browser and from `curl`, before any real phone call. This is the quick test
path. The full deployment and live-call path is in
[deployment-and-live-testing.md](deployment-and-live-testing.md).

**Status:** the Render service is live at
<https://twilio-voice-ai-agent-track1.onrender.com> and the endpoints in
section 5 were seen on 2026-12-13. No real phone call has run yet.

---

## 1. What the test proves

- The container builds and starts.
- The server answers on a public HTTPS URL.
- `/twiml` builds the WebSocket URL from `PUBLIC_BASE_URL`.
- The settings the agent needs are present.

It does **not** prove the call path. `/ws`, Gemini, speech and SMS only run
during a real call.

## 2. Create the service

The repository has `Dockerfile` and `requirements.txt` at the root. There is
no `render.yaml`, so set the fields by hand.

| Render field | Value |
| --- | --- |
| Source Code | the GitHub repository, `main` branch |
| Language | **Docker** |
| Branch | `main` |
| Region | nearest to the callers |
| Root Directory | **empty** (the `Dockerfile` is at the repo root) |
| Dockerfile Path | `Dockerfile` |
| Instance Type | **Free** |
| Health Check Path | `/health` |
| Auto-Deploy | on, or deploy by hand after a push |

Render builds the image, then runs the container command from the
`Dockerfile`: `uvicorn src.main:app --host 0.0.0.0 --port $PORT`. Render sets
`PORT` and `WEB_CONCURRENCY`.

## 3. Environment variables

Set these in the Render dashboard, under **Environment**. Names only here;
never put a real value in the repository.

| Name | Value for a quick test |
| --- | --- |
| `PUBLIC_BASE_URL` | `https://<service-name>.onrender.com` — copy the real URL after the first deploy |
| `GEMINI_API_KEY` | the real key, marked **Secret** |
| `BUSINESS_NAME` | optional, for example `Habesha Services` |
| `BOOKINGS_DB_PATH` | `/tmp/bookings.sqlite3` — the free disk is temporary |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER` | only needed for the SMS step |

Order that avoids a wrong `/twiml`:

1. Create the service with **no** `PUBLIC_BASE_URL`.
2. Deploy and copy the service URL from the top of the page.
3. Add `PUBLIC_BASE_URL` with that URL and **save** — a saved variable starts
   a new deploy.
4. Run the checks in section 5.

Without `PUBLIC_BASE_URL` the server still starts. `/twiml` then returns the
placeholder host, so Twilio cannot connect.

## 4. Deploy

- A push to `main` starts a deploy when Auto-Deploy is on.
- A changed environment variable starts a deploy when you save it.
- To deploy by hand: **Manual Deploy → Deploy latest commit**.

The build log shows `==> Your service is live` when the new version answers
its health check. A code change is a real rebuild. A change to only a variable
reuses the cached build layers.

## 5. Check the endpoints

Replace the host with your own service URL.

| Check | Command | Expected |
| --- | --- | --- |
| Health | `curl -s https://<host>/health` | `{"status":"ok","service":"voice-agent"}` |
| Readiness | `curl -s https://<host>/ready` | `{"ready":true,"blocking":[],"warnings":[]}` |
| Status page | `curl -s https://<host>/` | HTML, `200`, "Agent is running" |
| Status JSON | `curl -s https://<host>/status.json` | JSON with `voice_socket` and `webhook_url` |
| TwiML | `curl -s -X POST https://<host>/twiml` | XML with `wss://<host>/ws` and no placeholder host |
| Docs | open `https://<host>/docs` | FastAPI's page lists the routes |

`/ready` checks that a setting **name** exists. It does not check that the
value is correct. Read `/status.json` for the real socket and webhook URLs.

## 6. What the status page shows

`GET /` is a small page for a person, not a machine. It refreshes every 30
seconds and shows:

- The state: "Agent is running", or "Agent is running, but not ready".
- Business name, model and default language.
- The voice socket URL and the full Twilio webhook URL, ready to copy.
- The blockers and warnings from `/ready`, as short sentences.
- Active calls right now, and the uptime of this instance.
- Links to `/health`, `/ready`, `/status.json` and `/docs`.

`GET /status.json` returns the same facts as JSON:

```json
{
  "service": "voice-agent",
  "status": "ready",
  "ready": true,
  "business": "Habesha Services",
  "model": "gemini-2.5-flash",
  "language": "en-US",
  "voice_socket": "wss://<host>/ws",
  "webhook_url": "https://<host>/twiml",
  "active_calls": 0,
  "uptime_seconds": 18.8,
  "blocking": [],
  "warnings": []
}
```

Both pages show setting **names** only. They never show a secret value. Do not
add a value to either one.

## 7. Point Twilio at the service

1. Twilio Console → **Phone Numbers → Manage → Active numbers** → your number.
2. **Voice Configuration** → **A call comes in** → **Webhook**.
3. URL: the `webhook_url` from `/status.json`, method **POST**.
4. Save, then call the number and watch the Render **Logs** page.

`/ws` is not entered anywhere. The server puts it inside the TwiML.

## 8. Logs to read

| Line | Meaning |
| --- | --- |
| `Application startup complete` | the app started |
| `GET /health ... 200` | Render's health check is happy |
| `POST /twiml ... 200` | Twilio asked for the call instructions |
| `turn_seconds` | how long one spoken turn took |
| `dtmf` | a keypad press arrived |
| `64101` | Twilio refused a TwiML or provider setting `[TO VERIFY IN LIVE TEST / DOCS]` |

## 9. Limits of the free instance

- The free disk is temporary. A restart loses the booking file. That is why
  `BOOKINGS_DB_PATH` points at `/tmp`.
- A free instance sleeps after a period with no traffic, and the next request
  waits for it to wake `[TO VERIFY IN LIVE TEST / DOCS]`. Call twice if the
  first call fails at once.
- One instance serves the calls. That is enough for a demo.

## 10. If a check fails

| Symptom | Check first |
| --- | --- |
| Deploy fails at build | the build log, `requirements.txt`, the `Dockerfile` path |
| Service is live but `/` is `404` | the deployed commit — the status page arrived in `e5eb63c` |
| `/twiml` shows `your-host.example.com` | `PUBLIC_BASE_URL` is missing; add it and save |
| `/ready` lists a blocker | the named variable, then save and redeploy |
| `/ready` is green but the call fails | the Render logs, then the Twilio webhook URL and method |
| A change does not appear | did the push finish, and is the deployed commit the one you tested |

## 11. Google Cloud Run

Nothing on these endpoints is Render-specific. The page reads
`PUBLIC_BASE_URL` and `PORT`, so Cloud Run needs the same two variables and
its own service URL in `PUBLIC_BASE_URL`. See section 5 of
[deployment-and-live-testing.md](deployment-and-live-testing.md).
