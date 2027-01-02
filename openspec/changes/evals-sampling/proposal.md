## Why

[#8](https://github.com/QuBrain/teacher-ai-explainer/issues/8) asks for a repeatable eval suite to score a model change. The suite exists (`projects/evals/`) but a run cannot answer the question it is asked, for two reasons.

**The sampling settings are never applied.** `run_evals.py:72` and `eval_sweep.py:78` call `load_settings()` with no model, before the per-model loop. `Settings.options` is therefore `{}` and `max_calls` is always `cases.toml`'s 30, so `models.toml`'s `temperature`, `top_p`, `think` and per-model `max_calls` have never reached a call. Every stored result was produced at the backend's hardcoded `temperature=0.1`. [#D51](docs/explanation/decisions/evals.md) describes behaviour the code does not have.

**The backend cannot be given a sampling setting.** `temperature=0.1` is a literal in `standalone.py:146`, inside the tool-call loop. The harness patches `litellm`'s response rather than the request, so nothing above the loop can change a knob.

Measured on 2026-01-01: `just eval-test` fails at `tests/test_checks.py:336` and `:346`, because those assertions describe the cap and temperature the code was expected to apply.

## What Changes

- **BREAKING**: `websocket_endpoint` no longer contains the inference loop. A generator in `teacher_ai/turn.py` yields node events; the endpoint sends them. The endpoint keeps `receive_text`, the cancel race and `asyncio.create_task`.
- **NEW**: `run_turn` takes its completion callable and its sampling as arguments, defaulting to today's behaviour (`temperature=0.1`), so the shipped server and a caller that supplies both run the same code.
- **NEW**: `models.toml` gains `[[variant]]` blocks. A variant names one knob set; `model_settings` merges `[defaults]` ← `[model."<name>"]` ← variant.
- **NEW**: `--models-file` / `EVALS_MODELS_FILE` selects a different `models.toml`. The shipped file stays the default.
- **FIX**: `SAMPLING_KEYS` covers every knob that reaches the Ollama wire, measured against a recording fake server: `temperature`, `top_p`, `top_k`, `seed`, `presence_penalty`, `frequency_penalty`, `repeat_penalty`, `repeat_last_n`, `min_p`, `typical_p`, `num_keep`, `num_ctx`, `num_predict`, `stop`, `think`. `seed` and `repeat_penalty` were the two named in review; `num_ctx` is included because the Ollama default is documented as 2048 and stored turns average 2,295 prompt tokens per call.
- **FIX**: both entrypoints resolve settings per model and per variant inside the loop.
- **NEW**: a result file records the variant and the sampling that produced it, so a row can be attributed without knowing which command wrote it.

## Capabilities

### New Capabilities
- `model-sampling`: the eval harness applies a named sampling configuration to every call, and records which one it applied.

### Modified Capabilities
- `eval-run`: one result file per model-and-variant pair, rather than per model.

## Out of scope

- What the report prints. Ticket 2.
- The checks that detect a harness regression. Ticket 3.
- Changing the rubric, the judge, or the case set.

## Impact

- `projects/backend/teacher_ai/turn.py` — new
- `projects/backend/teacher_ai/standalone.py` — endpoint reduced to socket plumbing
- `projects/evals/harness.py`, `support.py`, `run_evals.py`, `eval_sweep.py`, `report.py`, `models.toml`
- `projects/evals/tests/test_checks.py` — the two stale assertions
- `docs/explanation/decisions/evals.md` — D52, D53
