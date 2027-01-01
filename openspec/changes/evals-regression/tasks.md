## 1. Fail on the bug that shipped

- [ ] 1.1 Test: `run_evals`'s loop, driven with a stub callable and a temporary `models.toml`, passes that model's and variant's sampling into the call
- [ ] 1.2 Confirm 1.1 fails against `HEAD` before ticket 1, and passes after — this is the evidence it tests the broken thing
- [ ] 1.3 Test: `eval_sweep` iterates model × variant and writes one file per pair
- [ ] 1.4 Test: a per-model `max_calls` from the settings file reaches the budget, not `cases.toml`'s

## 2. Assert the shape of a stored result

- [ ] 2.1 `REPORT_KEYS` — the list of case keys `report_from_results` reads, beside the code that reads them
- [ ] 2.2 Test: `report.write` writes every key in `REPORT_KEYS` for every case
- [ ] 2.3 Test: `render` over one stored run with scores shows a number in every `Judge` cell, never the dash
- [ ] 2.4 Test: a case carrying the old `maths-in-derivations` name still reports

## 3. Drive the harness with stubs

- [ ] 3.1 Test: the budget cancels at `max_calls` and the recorded count never exceeds it
- [ ] 3.2 Test: a response with no tool call gives `prose-reply` and keeps the text
- [ ] 3.3 Test: unparsable tool arguments give `tool-call-unparsable`
- [ ] 3.4 Test: no completion at all gives `no-call`
- [ ] 3.5 Test: an idle timeout after some nodes gives `nodes-present` and the nodes are kept
- [ ] 3.6 Test: the completion callable receives exactly the sampling in `Settings.options`, no more and no fewer keys

## 4. Pin the socket contract

- [ ] 4.1 Test in `projects/backend/tests/test_websocket.py`: a frame the endpoint sends equals the event the generator yielded, field for field
- [ ] 4.2 Test: a cancel during an in-flight generator closes it and still sends `cancelled`
- [ ] 4.3 Confirm `test_adversarial.py` and `test_edge_cases.py` pass unchanged

## 5. Make the omission impossible

- [ ] 5.1 `.github/workflows/ci.yml` gains an `evals` job: `uv sync --locked`, ruff, pytest, mirroring the `lib` job
- [ ] 5.2 Confirm the job fails when a test is deliberately broken, then revert
- [ ] 5.3 Test in `utils/tests`: every Python unit `check_layout.py` accepts has a job named for it in `ci.yml`, so a new unit cannot ship without one

## 6. Document

- [ ] 6.1 D56 in `decisions/evals.md`: the evals unit is tested in CI; the offline tests need no model, which is not the claim D47 makes
- [ ] 6.2 D47 gains a line saying what it does not cover and pointing at D56
- [ ] 6.3 `README.md` "Test it" section: what the offline suite now covers
- [ ] 6.4 `AGENTS.md` eval-job paragraph corrected to say the unit is in CI, and only a *run* is not

## 7. Verify

- [ ] 7.1 `just test` green, including `projects/evals`
- [ ] 7.2 `gh run view` on the branch: the `evals` job appears and passes
- [ ] 7.3 Revert each of the three original defects in a scratch branch and confirm a test fails for each
