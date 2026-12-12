# Skill: tdd-workflow

Use this skill for every change to `src/`. The order is not optional.

## The loop

1. **Pick one behavior.** One sentence: "the socket answers a prompt with
   text". Not "build the server".
2. **Write the test.** Put it in `tests/test_<module>.py`. Use a fake for every
   outside service.
3. **Run it red.** `python -m pytest tests/test_<module>.py -q`. Read the
   failure. If it fails for a different reason than you expected, fix the test
   first.
4. **Write the smallest code.** No options nobody asked for. No new module
   unless the plan names it.
5. **Run it green.** `python -m pytest -q`.
6. **Refactor.** Rename, split, remove duplication. Run the suite again.
7. **Commit** the test and the code together.

## Test style for this repo

- Inject, do not patch, when the code allows it: `VoiceLLM(client=fake)`,
  `create_app(llm_factory=fake_factory)`.
- Use `fastapi.testclient.TestClient` for routes and the WebSocket
  (`client.websocket_connect("/ws")`). No live server, no ngrok, no phone.
- Keep each test under ~20 lines. One behavior per test.
- Assert the spoken result and the side effect (session removed, tool called),
  not private attributes.
- Cover the sad paths in the same cycle as the happy path: empty input, bad
  value, timeout, provider error, unknown message type, disconnect.
- Time tests use a tiny timeout (`timeout_seconds=0.2`) and a sleeping fake.
  Never sleep for a real model call in a test.

## Fakes to reuse

```
class FakeResponse:
    def __init__(self, text=None, function_calls=None):
        self.text = text
        self.function_calls = function_calls or []

class FakeClient:
    models = self
    def generate_content(self, **kwargs): ...
```

## Definition of done for a cycle

- New tests fail before the code, pass after.
- `python -m pytest -q` is fully green.
- No network, key or phone needed to run the suite.
- No test was deleted or loosened to get green.
- Commit made; hash and `git status` reported.
