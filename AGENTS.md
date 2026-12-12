# AGENTS.md — rules for every session in this repository

This file is the first thing to read before you change code here. The rules
below override convenience. If a request conflicts with them, say so and stop.

## 1. Project goal

Build the Track 1 entry for the Twilio Voice AI Hackathon: one phone number
that answers a real call, holds a natural conversation, speaks **English and
Amharic**, and finishes a real task with tools (availability check, booking,
SMS). Twilio ConversationRelay does the speech work. Our FastAPI server keeps
one AI session per call and calls real tools.

- Plan and roadmap: `docs/project-plan.md`. Follow it.
- Competition rules: `docs/competition-goal.md`.
- Use case of record: appointment booking for a service business.

## 2. Read-only areas

- `reference-projects/` is third-party code, kept for study. **Never edit,
  move, format, lint, commit or delete anything inside it.**
- `docs/TWILIO VOICE AI HACKATHON.pdf` is an uploaded reference. **Never edit
  or delete it.**
- Do not add rules, dependencies or refactors inside those paths.

## 3. Test-driven development (TDD) is required

Every change to `src/` follows three steps, in this order:

1. **Red** — write the failing test in `tests/` first. Run it. See it fail for
   the reason you expect.
2. **Green** — write the smallest `src/` code that passes. No extra features.
3. **Refactor** — clean up while the tests stay green.

Rules:

- Tests use `pytest`. Run `python -m pytest -q` from the repository root.
- One test file per module: `tests/test_<module>.py`.
- A test must not need the network, a real API key, or a phone call. Inject
  fakes: pass `client=` to `VoiceLLM`, `llm_factory=` to `create_app`.
- A test that cannot fail is not a test. Assert behavior, not implementation
  details.
- Do not delete or weaken a test to make a build pass. Fix the cause.

## 4. Secrets

- No real keys, tokens or phone numbers in the repository. Ever.
- `.env` is gitignored. `.env.example` lists **names and placeholders only**.
- Never copy a value from an environment variable into a file, a test, a log
  line or a commit message.
- Keys reach the app through the environment: `GEMINI_API_KEY`,
  `PUBLIC_BASE_URL`, `BUSINESS_NAME`, `LLM_TIMEOUT_SECONDS`.
- If a key is missing, the app must degrade with a spoken fallback, not crash.

## 5. Facts discipline

- Do not invent Twilio behavior, attribute names, language codes, provider
  pairs or model names.
- Every unverified platform claim in code, docstring or document carries the
  tag `[TO VERIFY IN LIVE TEST / DOCS]`.
- A claim needs one of: our own live call, the reference code, or an official
  docs page. Keep the link or the date next to the claim.
- When a live test confirms or rejects an item, update the tag in the same
  commit.

## 6. Voice quality rules (the caller must never hear silence)

- Every turn ends with text sent back to Twilio: an answer, a fallback
  sentence, or a hand-off. No path returns nothing.
- Model calls have a timeout (`LLM_TIMEOUT_SECONDS`, default 8). On timeout,
  error or empty text, return the short fallback sentence for the active
  language.
- Tool calls are capped (`max_tool_rounds`, default 3). On the last round,
  answer from what we have.
- A tool must return a plain sentence. It never raises to the caller and never
  returns a stack trace or `None`.
- `interrupt` clears the pending answer for that call. It never leaves the
  socket in a half-open state.
- Disconnect, error and failed setup all remove the session for that Call SID.

## 7. Languages are data

- Language codes, greetings, providers and voices live in one registry
  (`src/languages/__init__.py`). Spoken text rules live in
  `src/languages/prompts.py`. Do not hardcode a language in the call flow.
- Adding a language must be: one registry entry, one greeting and fallback
  sentence, one spoken-name alias. No change to `src/main.py`, `src/relay.py`,
  `src/conversation.py`, `src/session.py` or `src/llm.py`.
- Unknown language input falls back to English and says which languages the
  agent speaks.

## 7b. Business tools are data

- Tools live in `src/tools/`. A tool is one plain function that returns a
  short sentence, plus one schema.
- Add a tool: write the function, give it a schema, register it in
  `src/tools/__init__.py`. Do not edit `src/relay.py` or `src/conversation.py`.
- A tool never raises to the caller and never returns `None` or an error code.
  The registry turns a failure into a sentence.

## 8. Code rules

- Python 3.12. Type hints on public functions. Small modules, one job each:
  `main.py` transport, `relay.py` protocol, `conversation.py` one turn,
  `llm.py` provider, `tools/` business actions, `languages/` words.
- No deprecated modules. **`audioop` is removed in Python 3.13: never use it.**
  The ConversationRelay path needs no audio handling.
- Dependencies: only what `requirements.txt` lists. Ask before adding one.
- Keep `src/` import-safe: importing a module must not open a socket, read a
  key or create a client.

## 9. Commit rules

- One completed cycle, one commit. Stage only the files of that cycle.
- Never commit `reference-projects/`, `.env`, `.venv/`, `__pycache__/` or
  `.pytest_cache/`.
- Commit message: short subject in the imperative, then one or two sentences
  that say why.
- Do not push unless the work is committed and the user said to push.
- Report the commit hash and the `git status` summary to the user.

## 10. Skills

Read these before you start a cycle:

- `.agent/skills/tdd-workflow/SKILL.md` — the red, green, refactor loop.
- `.agent/skills/twilio-gemini-voice/SKILL.md` — the Twilio and Gemini
  protocol facts, timeouts and fallbacks.
