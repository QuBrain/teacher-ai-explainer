## Context

Three defects shipped and survived: sampling that never reached a call, a report field that was read but never written, and a unit missing from CI. They share a cause. Each crossed a boundary — `models.toml` to a call, a property to JSON, a directory to a workflow — and every existing test sat inside one side of that boundary.

The tests were not wrong. `test_a_model_override_beats_the_default_cap` calls `load_settings(model=...)` directly, so it exercises the merge correctly. The bug was that nothing called it that way from the entrypoints. A test of a function is not a test of its callers.

## Goals

- A bug that crosses a boundary fails a test in CI.
- No test needs a model, a network, or a key.
- The tests survive ticket 2 changing the report's wording.

## Decisions

### Test the call site, not only the function

The sampling bug is caught by one test: build a `RunConfig` and a settings file, run `run_evals`'s loop over a stub, and assert the kwargs the completion callable received contain the variant's keys. That test fails before ticket 1 and passes after, which is the evidence it tests the thing that was broken.

**Rejected**: asserting `load_settings(model=...)` returns the right dict. That test passed the whole time.

### Assert the shape of stored results, not their content

```python
def test_every_key_the_report_reads_is_written(tmp_path):
    written = json.loads(report.write("x", [measurement], directory=tmp_path).read_text())
    for key in REPORT_KEYS:
        assert key in written["cases"][0]
```

`REPORT_KEYS` is the list `report_from_results` reads. It fails on the `judge_median` bug and on the next one like it. It does not care what the values are.

A second test renders one stored run and asserts every row with a score shows a number, which catches the same bug one level up, in the document a person actually reads.

### Drive the harness with a stub, not a fake server

Ticket 1 makes `run_turn` take its completion callable. A test passes a callable that returns canned responses and asserts:

- the budget cancels at `max_calls` rather than overshooting
- a response with no tool call produces `prose-reply` and preserves the text
- a response with unparsable arguments produces `tool-call-unparsable`
- no completion at all produces `no-call`
- the sampling the settings carry is what the callable was given

Before ticket 1 the equivalent test needed `TestClient`, a thread and a patched module global; that is why none existed.

### The backend's socket contract is pinned once

`test_websocket.py` gains a test that feeds the endpoint a stub generator event and asserts the frame the client receives is byte-identical to what the generator yielded. The generator is the measured path; the socket is the shipped path; this is the only test that says they agree.

### CI runs the offline tests, and nothing else

An `evals` job mirroring the existing `lib` job: `uv sync --locked`, `ruff check`, `pytest`. Two minutes, no secrets.

Lint already covers the unit, because the backend job runs `ruff check ../..` from `projects/backend`, which is the repo root. Only the tests are missing, so the job adds them and does not restate the lint. Verified 2026-01-01 by adding an unused import to `harness.py` and watching `ruff check ../..` fail on it.

**Rejected**: a CI job that runs a sweep. [#D47](docs/explanation/decisions/evals.md) is right that a runner has no model, and a job that silently skips is worse than no job.

**Rejected**: pinning the report's exact output. Ticket 2 changes it deliberately; a golden file would make that a fight.

## Risks

- **A stub is not the model.** These tests pin the harness's own behaviour, not the backend's fidelity to Ollama. The `ollama/` tool-call finding — that `/api/generate` receives `format: "json"` instead of `tools` — is not caught by any of this, because it lives in LiteLLM. Recording it as a decision and leaving a test that asserts the model string keeps its provider prefix is the most that can be done cheaply.
- **`REPORT_KEYS` drifts.** It is a list maintained by hand beside the code that reads it. If it is not updated when the report starts reading a new key, the test weakens. The mitigation is that adding a key to the report is the same edit, in the same file.
