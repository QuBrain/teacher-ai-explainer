## Why

The bugs ticket 1 fixes were not subtle, and nothing caught them.

`models.toml`'s sampling has never reached a call, because `load_settings()` is called once, outside the loop, with no model. [#D51](docs/explanation/decisions/evals.md) documents the behaviour the code does not have. The unit tests written alongside it assert `max_calls == 20` where `models.toml` says 50, and `temperature == 0.0` where it says `0.1` — so `just eval-test` has been red since the file was written, and the failure was indistinguishable from a test that had gone stale on purpose.

**`projects/evals` tests never run in CI.** `.github/workflows/ci.yml` has jobs for `layout`, `lib`, `backend` and `frontend`, and none for `evals`. Lint does reach the unit — the backend job runs `ruff check ../..` from `projects/backend`, which is the repo root — so `ruff` would have flagged an unused import in `harness.py`; verified on 2026-01-01 by adding one and watching it fail. `pytest` does not reach it. `AGENTS.md:310` says the unit has no CI job because a *run* needs a reachable model; nothing follows from that about the checks, the arithmetic, the precedence rules and the report, which need no model. The stated reason was about running evals, and the consequence was not running the tests.

The same class of bug reached the report: `judge_median` is a property, so `case.get("judge_median")` reads a key that is never written, and every per-case row printed `—` in a report whose summary said 3. A single test rendering one stored run would have caught it.

## What Changes

- **NEW**: `projects/evals` gets a CI job, running lint and the offline tests. No model, no keys, no network.
- **NEW**: a test that every key a check or a report reads from a stored result is written by `report.write`. This is the `judge_median` bug as an assertion rather than as a lesson.
- **NEW**: a test that the sampling a `[[variant]]` produces is the sampling the harness passes and the file records — one test spanning `models.toml`, `load_settings`, `run_turn`'s kwargs and the JSON. The three-link chain is where the model-settings bug lived.
- **NEW**: `harness` is driven with a stub completion callable, so the loop, the budget, the cancel path and the outcome classification are testable without a model. Ticket 1 makes this possible by removing `TestClient`.
- **NEW**: the `evals` CI job runs the same `pytest` that `just eval-test` already runs, so the suite that has been red since it was written turns green and stays green.
- **NEW**: the backend's `tests/test_websocket.py` gains a contract test: a node event produced by the generator is what the socket sends, field for field.

## Capabilities

### New Capabilities
- `eval-ci`: the evals unit is linted and tested on every push, without a model.
- `contract-tests`: settings, results and the socket contract are asserted where they cross module boundaries.

### Modified Capabilities
- (none)

## Out of scope

- A CI job that runs evals. It needs a model, and [#D47](docs/explanation/decisions/evals.md) still holds: a job that skips when no key is set reports green on a run that never happened.
- Golden-file tests of the report's exact text. The document is meant to change; a test that pins every character would make improving it expensive. The assertion is on the fields it reads, not its wording.

## Impact

- `.github/workflows/ci.yml` — an `evals` job
- `projects/evals/tests/` — new files
- `projects/backend/tests/test_websocket.py` — a contract test
- `utils/tests/` — the unit-to-job assertion
- `docs/explanation/decisions/evals.md` — D56 supersedes part of D47
