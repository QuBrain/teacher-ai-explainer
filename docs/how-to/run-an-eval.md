# Run an eval

How-to. Run the tutor evals, choose the models, and read the output. What each metric means is [projects/evals/README.md](../../projects/evals/README.md); why the harness is shaped this way is [decisions/evals.md](../explanation/decisions/evals.md).

## 1. Point it at a model

```sh
export EVALS_TUTOR_MODEL=ollama/gemma4:cloud
export EVALS_JUDGE_MODEL=ollama/gpt-oss:20b-cloud
```

Both default to a cloud Ollama tag. A model on this machine's hardware needs `LLM_RUN_LOCAL_INFERENCE=1` or the run refuses to start. Google models need their own key.

## 2. Run one case

```sh
just eval-case linear-easy
```

One case is the loop while you are changing a prompt or a check: it costs cents and finishes in under a minute. `--score`/`--no-score` (or `EVALS_JUDGE=off`) drops the judge when you only want the free checks and the timings.

## 3. Run the set

```sh
EVALS_REPEATS=3 just eval my-label
just eval-sweep "ollama/gemma4:cloud ollama/gpt-oss:20b-cloud" --no-score   # several models
just eval-sweep "ollama/gemma4:cloud" --case quadratic --case linear-easy   # a sub-set of cases
```

One pass is not a measurement: the same prompt on the same model has produced 9, 16, 21 and 142 nodes. Three repeats is the cheapest run that shows a spread. `just eval-sweep` writes one result file per model, named after it, and `just eval-report` then puts them side by side.

## 4. Read it

```sh
just eval-report                      # every result on disk, compared
just eval-report my-label             # one run
just eval-report > report.md          # markdown, ready to attach to a PR
```

The report leads with one line per run, so two models sit side by side without re-running either, then each run's per-case table. `judge` shows `-` when no verdict was returned, and the run says which model was unsuitable. Nothing uploads the report: share the output or the JSON in `projects/evals/results/`.

## 5. If tracing is on

```sh
export HERMES_LANGFUSE_PUBLIC_KEY=pk-lf-...
export HERMES_LANGFUSE_SECRET_KEY=sk-lf-...
export HERMES_LANGFUSE_BASE_URL=http://<host>:3000
```

Each `completion` call appears as a trace tagged `evals`, named by case. It shows the backend's calls, not the websocket turn, so the 1.2s pacing the board used to pay and the render time are still the harness's own numbers.
