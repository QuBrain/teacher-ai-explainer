# Decisions: evals

Explanation. Each entry is one decision and the reason for it; a comment cites the number and stops. Index: [decisions.md](../decisions.md).

### D40 The harness drives the real websocket

`harness.py` imports `teacher_ai.standalone`, points it at the model under test through `LLM_PROVIDER`, `MODEL_NAME` and `LLM_URL`, reloads it, and sends the prompt over `/ws/reason` with `TestClient`. It patches `standalone.completion` with a recorder that delegates to the real function and logs duration and `usage`. Nothing in the backend was changed to be measurable: a copy of the loop in the harness would drift from the thing it measures, and a hook in the server would be eval code shipped to production. The module is reloaded because the server reads those variables at import; without it every run would use whichever provider was first imported.

### D41 The judge returns its verdict through a tool call

`judge.py` forces a `record_verdict` tool call rather than a JSON schema. Measured against eight models, every one produced a parsable verdict through the tool, while `llama3.1:8b` took 14.3s under `format` and 3.4s without. Pinning both frameworks to the tool call also means a comparison measures the judge and not the parsing. The rubric is one string, applied to one transcript per call, with a fresh message list each time so no case sees another's context.

### D42 Cost is arithmetic over a pinned table, and an upper bound

Prices live in `prices.toml` per million tokens, with optional `off_peak_*` keys for a model that charges by the clock and `above_200k_*` for a model that charges more above a prompt size; a missing key means that rate does not apply, so most rows carry only `input` and `output`. No cached-input rate is applied, because LiteLLM reports no cache split for these providers: every input token bills at full price and the figures overstate rather than understate. Tiers are tested per call against that call's own prompt tokens, because the 200K threshold is per request and a single tutor turn sends the whole conversation each time.

### D43 Langfuse credentials are read from either name

`tracing.py` copies `HERMES_LANGFUSE_PUBLIC_KEY`, `HERMES_LANGFUSE_SECRET_KEY` and `HERMES_LANGFUSE_BASE_URL` onto the bare names LiteLLM reads, so one exported set serves both tools. The callback needs `langfuse>=4.7,<5`: at 5.x LiteLLM logs `litellm requires langfuse>=4.7,<5` and drops the trace without failing the call. The pin is in the `dev` group, not an optional one, because `uv sync` installs `dependencies` and `dev` and nothing else: a group that no recipe installs made tracing work on one machine and raise `ModuleNotFoundError` on the next. The objection to a telemetry SDK is about the deployable backend shipping `LITELLM_TELEMETRY`; this unit is a test harness and is never deployed.

### D44 A model outside the fleet needs a flag

`policy.py` permits a model whose Ollama reference ends in `:cloud` or `-cloud`, and any Google provider. Anything else — a model on this machine's own hardware — needs `LLM_RUN_LOCAL_INFERENCE=1`, and `run_evals.py` exits 2 having run nothing when it is refused. Both spellings are required: Ollama renders `gpt-oss:20b` with the cloud tag as `gpt-oss:20b-cloud`, and matching only `:cloud` refused it. A local model's cost is declared by an `[[override]]` in `prices.toml` with a `basis` string, so what a run attributes to its own hardware is the operator's choice, and an undeclared one reports as unattributed rather than as free.

### D45 A judge that does not return a verdict is not a judge

`Verdict.score` is `int | None`, and a reply that omits the tool call, or returns a score outside 1–5, sets `suitable_judge=False` with `score=None`. A zero would average into the table as a harsh judge rather than a broken one, so no score is recorded and the turn is excluded from the score summary; the run prints the model's own words in place of the verdict. Measured: `beam:cloud`, `gpt-oss:20b-cloud` and `kimi-k3:cloud` each returned a valid verdict on a one-line probe and then answered a real transcript in prose, which is why the check runs on every turn rather than once.

### D46 Eval cost is an appendix, not a column

A run costs what the tutor spent and what the judge spent to measure it. The judge's tokens and dollars are kept out of the summary and printed after it, under a heading that says they are the price of measuring. Measured on one case, the judge cost $0.00139 against a tutor cost of $0.00323, so folding the two together would misstate the comparison a report exists to make.

### D47 CI runs the static gates, not a run

`just check`, `npm run lint`'s Python counterpart and `tests/` cover the eval unit, and CI may run them because they need no model. A run needs a reachable model and there is no deterministic access to one on a runner, so `ci.yml` has no eval job and reports are shared out of band. The alternative — a job that skips when no key is set — reports green on a run that never happened.

### D48 The report is rebuilt from stored results

`report_from_results.py` reads `results/*.json` and writes the report, so comparing two models costs no model calls and a run is never re-executed to be described. It leads with one line per run — cases, failures, median nodes, wall, model time, cost, judge and suitability — then each run's cases, then the appendix. The graphs stay in the JSON and out of the report: a comparison over five runs would otherwise carry several hundred kilobytes of LaTeX that nobody reads to compare two numbers.

### D49 A eval-sweep writes one result per model, and the report joins them

`eval-sweep.py` runs several models over the whole case set or a `--case` subset, writing `results/<model>.json` per model with its name and judge recorded, so each file stands alone and a failed eval-sweep still leaves what finished. `report_from_results.py` then joins them: a comparison of runs, then a matrix of cases against models carrying nodes and cost, then each run's cases and the appendix. One file per model rather than one file per eval-sweep, because a file that names its model can be copied, shared, and compared against a run from a month ago without knowing what produced the eval-sweep it came from.

### D51 Sampling, thinking and spend caps are per model, in their own file

`models.toml` holds a `[defaults]` table and a `[model."<name>"]` table that overrides it, because these settings are properties of a model rather than of the eval. `temperature`, `top_p`, `top_k`, `presence_penalty`, `frequency_penalty` and `think` are applied in the harness recorder, since the backend hardcodes `temperature=0.1`; `think` is optional because `gemma4:cloud` ignores it while `glm-5.3-flash:cloud` produces thinking text. `max_calls` caps the tutor per model — the same prompt has produced 7 to 142 nodes on `gemma4:cloud` — and `judge_max_calls` caps the judge separately and higher, because a verdict is one call per repeat and a judge that needs four attempts is still a judge. Both caps cancel rather than truncate: the tutor sends `{"type": "cancel"}` and the case records `inference budget spent`.
