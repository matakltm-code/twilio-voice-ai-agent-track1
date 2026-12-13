# Deployment and Testing Workflow (Start to Finish)

**No, there is no browser frontend or visual UI to click on.** Your project is a **pure backend voice server**—the "user interface" is a real telephone call (dialing your Twilio phone number from your mobile phone).

Here is how the entire deployment and testing workflow works from start to finish:

---

## 1. Visual Workflow: How It Connects

```text
[1. Cloud Run / Host]  ──▶  Runs your FastAPI container (no webpage, only API/WebSocket endpoints)
         ▲
         │  (Twilio asks: "What do I do with this call?")
         │  POST /twiml  ──▶  Returns XML pointing to wss://<your-url>/ws
         │
[2. Twilio Phone Number] ◀──  [3. You Dial From Your Phone]
         │
         ▼  (Live audio converted to text & streamed back and forth)
[4. WebSocket /ws + Gemini + SQLite]  ──▶  Books slot & sends SMS back to your phone
```

---

## 2. Step-by-Step: What You Actually Do & See

### Phase A: Deploy & Check in Your Browser (API Endpoints Only)
Once you deploy to **Google Cloud Run** (or another host) and set your environment variables (`PUBLIC_BASE_URL`, `GEMINI_API_KEY`, and `TWILIO_*` for SMS), you verify the server is alive using simple URLs in your browser or `curl`:
* Open `https://<your-host>/` → You see a small status page: "Agent is running", the business, the model, the voice socket URL, the Twilio webhook URL, active calls and uptime. It is a status page, not a caller frontend; it shows setting names only, never a value.
* Open `https://<your-host>/status.json` → You see the same facts as JSON (`status`, `ready`, `voice_socket`, `webhook_url`, `active_calls`, `uptime_seconds`, `blocking`, `warnings`).
* Open `https://<your-cloud-run-url>/health` → You see JSON: `{"status": "ok", ...}`.
* Open `https://<your-cloud-run-url>/ready` → You see JSON confirming `"ready": true` (or listing any missing environment variable name). `[TO VERIFY IN LIVE TEST / DOCS]`
* *(Optional)* `POST` to `/twiml` returns the XML instructions Twilio will read. `[TO VERIFY IN LIVE TEST / DOCS]`

No Cloud Run deploy has run yet, so the three results above are the expected output, not seen output. `[TO VERIFY IN LIVE TEST / DOCS]`

### Phase B: Connect Your Twilio Phone Number
1. Log into the **Twilio Console** → **Phone Numbers → Manage → Active numbers** and click your Twilio phone number.
2. Under **Voice Configuration** → **A call comes in**, select **Webhook**, paste `https://<your-cloud-run-url>/twiml`, set method to **`POST`**, and click **Save**. *(You do not paste the `/ws` WebSocket URL anywhere; your server tells Twilio where `/ws` is automatically.)*

### Phase C: Test With a Real Phone Call (The Actual "Frontend") `[TO VERIFY IN LIVE TEST / DOCS]`
Pick up your phone and **dial your Twilio number**:
1. **Hear the Greeting:** Within ~2 seconds, the agent answers in English and offers Amharic (`press 1` or say `"Amharic"`). `[TO VERIFY IN LIVE TEST / DOCS]`
2. **Test Booking & SMS:** Say *"Book two people at eleven tomorrow"*. The agent checks `bookings.sqlite3`, speaks available times, confirms your booking, and triggers a real SMS to your phone. `[TO VERIFY IN LIVE TEST / DOCS]`
3. **Test Amharic & Language Switch:** Say *"Amharic"* or press `1`, then speak in Amharic to verify the voice switches mid-call. `[TO VERIFY IN LIVE TEST / DOCS]`
4. **Test Interruption (Barge-In):** Talk over the agent while it is speaking—it stops immediately and listens to your new sentence. `[TO VERIFY IN LIVE TEST / DOCS]`
5. **Watch Server Logs:** While calling, keep your **Cloud Run Logs** open on your laptop screen—you will see live turn logs (`turn_seconds`), incoming WebSocket events, and any Twilio errors (like `64101` if a voice/model setting needs tweaking). `[TO VERIFY IN LIVE TEST / DOCS]`

No real call, Gemini request or SMS has run yet. These five steps are the test plan, not seen results. `[TO VERIFY IN LIVE TEST / DOCS]`

---

## 3. Summary
* **No webpage to click:** You only use the **Twilio Console** once to paste your `/twiml` URL, and **Cloud Run Logs** on your screen to watch what happens behind the scenes. `[TO VERIFY IN LIVE TEST / DOCS]`
* **Your phone is the test tool:** Calling the Twilio number and receiving the SMS confirmation is the complete end-to-end test. `[TO VERIFY IN LIVE TEST / DOCS]`
