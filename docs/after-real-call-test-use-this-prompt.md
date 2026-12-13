# Prompt to use after a real call test

Use this file only after you run a real Twilio call and write down what you
saw and heard. Fill every line of the notes block with facts from that call.
Do not fill it from memory, from tests, or from another person's report.

Copy the whole prompt below into a new session. Keep the `[TO VERIFY IN LIVE
TEST / DOCS]` rule: remove a tag only when your notes or an official docs page
prove the item.

```markdown
You are a strict Python backend and release engineer working on my Twilio Voice AI Hackathon (Track 1: The Voice AI Agent) project. Follow `AGENTS.md`, `.agent/skills/tdd-workflow/SKILL.md`, `.agent/skills/twilio-gemini-voice/SKILL.md`, and `docs/project-plan.md`.

### Goal
Apply my real live-test findings to tests, code, and docs using TDD (Red -> Green -> Refactor), removing `[TO VERIFY IN LIVE TEST / DOCS]` ONLY for items actually proven by my notes or official docs.

### Real Live Test Notes
- Call connection & `/twiml` -> `/ws`: [describe what happened]
- English turn & `gemini-2.5-flash` behavior: [describe what happened]
- Amharic (`am-ET`) TTS/STT/language switching/DTMF: [describe what happened]
- Booking (`check_availability` / `book_appointment`) & SMS: [describe what happened]
- Section 7a tool-cap (`TOOL_TIMEOUT_SECONDS=2`) & turn latency: [describe what happened]

### Tasks
1. **TDD First:** Add/update tests in `tests/` first for any code, config, language, or TwiML fixes needed from the live call.
2. **Update Code & Docs:** Update `src/` and `docs/` (`docs/deployment-and-live-testing.md`, `docs/project-plan.md`, `docs/submission-notes.md`, `README.md`) accurately; keep any still-untested items tagged `[TO VERIFY IN LIVE TEST / DOCS]`.
3. **Verify & Commit:** Run compile check and `pytest -q`, confirm all tests pass, and commit to `main` (do not push unless instructed), reporting the commit hash and `git status`.

### Strict Guardrails
- Do NOT edit, commit, or delete anything inside `reference-projects/` or `docs/TWILIO VOICE AI HACKATHON.pdf`.
- Never commit real API keys, tokens, secrets, or `.env` files.
- Do NOT use deprecated/removed modules like `audioop`.
- Never invent live test results; keep unconfirmed items tagged `[TO VERIFY IN LIVE TEST / DOCS]`.
```
