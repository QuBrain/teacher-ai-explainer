# projects/evals

Reference and how-to for the evaluation harness. What it measures and why is [D40–D47](../../docs/explanation/decisions/evals.md).

Runs a tutor turn through the real backend, records what it cost and how long it took, then checks the graph and asks a judge for a friendliness score. Reports are shared out of band ([D47](../../docs/explanation/decisions/evals.md)).

## What a run measures

| Axis | Metric | Needs a model |
|---|---|---|
| Correctness of shape | `nodes-present`, `first-node-is-given`, `types-known`, `parents-present`, `parents-known`, `ids-unique`, `maths-in-derivations`, `labels-present` | no |
| Speed | `wall_ms`, `model_ms`, `calls` | no, recorded from the turn |
| Cost | `prompt_tokens`, `completion_tokens`, `cost_usd`, per-call rates | no, arithmetic over `usage` |
| Friendliness | `judge_median`, `judge_spread`, `judge_suitable` | yes |
| Eval cost | the appendix: judge tokens and dollars | yes |

Node *content* is only checked for form — a `Derivation` must contain LaTeX. Nothing checks whether the maths is right, and a wrong answer that is well-formed passes every check.

## Run it

The step-by-step is [run-an-eval.md](../../docs/how-to/run-an-eval.md).

```sh
just eval-case linear-easy      # one case
just eval                        # all ten, label "local"
just eval my-label               # all ten, label "my-label"
just eval-report > report.md     # collate every result on disk as markdown
just eval-sweep "ollama/a:cloud ollama/b:cloud"   # several models, whole set or --case subset
```

A run writes `results/<label>.json`. Those files are git-ignored: a measurement is not source.

A turn is cancelled after `max_calls` model calls (30, in `cases.toml`), and the case is marked `inference budget spent`. That is a spend cap, not a timeout: `turn_timeout_s` only stops the harness listening, and inference already running would keep spending without it.

The model is chosen by environment, not by a flag:

| Variable | Default | Sets |
|---|---|---|
| `EVALS_TUTOR_MODEL` | `ollama/gpt-oss:120b-cloud` | model under test |
| `EVALS_JUDGE_MODEL` | `ollama/gemma4:cloud` | model that scores friendliness |
| `EVALS_JUDGE` | **off** | `1` runs the judge and pays for it |
| `EVALS_JUDGE_REPEATS` | `3` | verdicts per transcript |
| `EVALS_REPEATS` | `1` | turns per case |
| `EVALS_OLLAMA_URL` | `http://localhost:11434` | Ollama base URL |
| `LLM_RUN_LOCAL_INFERENCE` | unset | `1` allows a model that is not `:cloud` or `-cloud` and not Google |

A flag beats the environment, which beats the default. `--score` / `--no-score` do what `EVALS_JUDGE` does, for one run.

### Tracing

Export the three Langfuse variables, or the `HERMES_` ones the same machine may already have; `tracing.py` copies them across ([D43](../../docs/explanation/decisions/evals.md)). With none set, tracing is off and nothing changes.

## Reading the report

The table is per case. `judge` shows `-` when the judge returned no verdict, which is not a score of zero, and a judge that answers in prose is blacklisted for the run rather than averaged in ([D45](../../docs/explanation/decisions/evals.md)).

The appendix is separate on purpose: it is the price of measuring, not part of any comparison between models ([D46](../../docs/explanation/decisions/evals.md)).

A single turn is not a measurement. The same prompt on the same model has produced 9, 16 and 21 nodes across runs, so compare only runs made with `EVALS_REPEATS` above one.

## Files

| File | Holds |
|---|---|
| `run_evals.py` | the command line, the case loop, the printed report |
| `eval-sweep.py` | many models against many cases; one result file each |
| `report_from_results.py` | collates stored results into one report: comparison, model-by-case matrix, appendix |
| `harness.py` | points the backend at the model under test, drives the websocket, records each call |
| `checks.py` | the eight deterministic findings |
| `judge.py` | the rubric and the tool-call verdict, plus suitability |
| `report.py` | cost and speed arithmetic, the table, the appendix, `results/<label>.json` |
| `policy.py` | which models may run without `LLM_RUN_LOCAL_INFERENCE` |
| `tracing.py` | Langfuse callback and the `HERMES_` → bare name mapping |
| `support.py` | paths, defaults, environment precedence |
| `cases.toml` | the ten cases |
| `prices.toml` | per-model rates, optional off-peak and 200K-tier keys, `[[override]]` for a declared rate |
| `models.toml` | per-model sampling, thinking, `max_calls`, and the judge's separate `judge_max_calls` ([D51](../../docs/explanation/decisions/evals.md)) |

## Test it

```sh
just eval-test
```

Offline: no model is called. It covers the checks, the rate arithmetic, the precedence rules and the judge's suitability rule.

## Known gaps

- Nothing verifies that a node's maths is correct.
- `tutor` tool calling differs between LiteLLM's `ollama/` route and the OpenAI-compatible `/v1` endpoint; the harness defaults to the native route, and one model already behaves differently between them.
- Cost is an upper bound: no cached-input rate is applied, because LiteLLM reports no cache split for these providers, so every input token bills at full price.
