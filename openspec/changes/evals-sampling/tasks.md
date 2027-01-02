## 1. The turn loop leaves the endpoint

- [ ] 1.1 Create `projects/backend/teacher_ai/turn.py` with `run_turn` as a generator: messages, completion callable, model, key, base, timeout, sampling, probe arguments, `on_node` hook
- [ ] 1.2 Move the tool-call loop, `session_mgr.add_node`, `session_mgr.add_edge` and the probe rewrite into it unchanged
- [ ] 1.3 Replace `temperature=0.1` with `sampling` merged over `{}`, defaulting to `{"temperature": 0.1}`
- [ ] 1.4 Reduce `websocket_endpoint` to `receive_text`, `asyncio.create_task`, iteration over the generator calling `send_json`, and the `CancelledError` handler
- [ ] 1.5 Run `projects/backend` `pytest`; `test_websocket.py` and `test_adversarial.py` must pass with no edit. If they do not, fix the extraction, not the tests
- [ ] 1.6 Add a test asserting a `cancelled` message still arrives for an in-flight turn

## 2. Settings reach the call

- [ ] 2.1 `report.load_models(path=None)` takes a path; add `report.variants(settings)` reading `[[variant]]`
- [ ] 2.2 `report.model_settings(settings, model, variant=None)` merges defaults ← model ← variant; leave `max_calls` and `judge_max_calls` model-level
- [ ] 2.3 `harness.SAMPLING_KEYS` becomes `temperature`, `top_p`, `top_k`, `seed`, `presence_penalty`, `frequency_penalty`, `repeat_penalty`, `repeat_last_n`, `min_p`, `typical_p`, `num_keep`, `num_ctx`, `num_predict`, `stop`, `think`
- [ ] 2.4 `harness.load_settings(path=, model=, variant=)`; `harness.run_turn` calls the generator with `complete=recorder` and `sampling=settings.options`
- [ ] 2.5 Delete `prepare_module`, the `importlib.reload`, `patch.object(standalone, "completion")`, `TestClient` and the reader thread from `harness.py`
- [ ] 2.6 `RunConfig.variant`; `support.MODELS_FILE_ENV`; `--models-file` on both entrypoints
- [ ] 2.7 `run_evals.py` and `eval_sweep.py`: resolve settings inside the loop; sweep iterates model × variant
- [ ] 2.8 `report.write` records `variant` and the resolved `sampling` dict

## 3. Variants are declared

- [ ] 3.1 Add `[[variant]]` blocks to `models.toml`: one changing nothing (the shipped baseline), one with `seed`, one with penalties, one with `num_ctx`
- [ ] 3.2 Set `num_ctx` explicitly in `[defaults]`, so a truncated turn is a choice rather than an Ollama default
- [ ] 3.3 Correct `tests/test_checks.py:336` and `:346` to the values `models.toml` holds
- [ ] 3.4 Test: a variant overrides a model key, a model key overrides a default, and a knob absent from all three is absent from `options`

## 4. Record what was sampled

- [ ] 4.1 Test: a written result file contains `variant` and `sampling`
- [ ] 4.2 Test: `--models-file` pointing at a temporary file is used in place of the shipped one
- [ ] 4.3 `report_from_results.py` prints `—` for a stored case with no `sampling`, not the current defaults

## 5. Document

- [ ] 5.1 D52 in `decisions/evals.md`: the loop is a generator, so the measured code is the shipped code
- [ ] 5.2 D53 in `decisions/evals.md`: sampling is per model and per variant, and is recorded with the run
- [ ] 5.3 Update the `decisions.md` index row for evals (it says D40–D49 and omits D51)
- [ ] 5.4 `README.md`: the fifteen knobs, `[[variant]]`, `--models-file`
- [ ] 5.5 `docs/how-to/run-an-eval.md`: one example sweep across two variants

## 6. Verify

- [ ] 6.1 `just test`
- [ ] 6.2 One live case on two variants, confirming the two result files differ and each records its sampling
