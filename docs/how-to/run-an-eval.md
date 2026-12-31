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
```

One pass is not a measurement: the same prompt on the same model has produced 9, 16 and 21 nodes. Three repeats is the cheapest run that shows a spread. The label names the result file.

## 4. Read it

```sh
$EDITOR projects/evals/results/my-label.json
```

The table prints per case. `judge` shows `-` when no verdict was returned, and the run says which model was unsuitable. The appendix prints what the eval itself cost, kept apart from the tutor's cost. Both files and the appendix are the report; nothing uploads them, so share the JSON.

## 5. If tracing is on

```sh
export HERMES_LANGFUSE_PUBLIC_KEY=pk-lf-...
export HERMES_LANGFUSE_SECRET_KEY=sk-lf-...
export HERMES_LANGFUSE_BASE_URL=http://<host>:3000
```

Each `completion` call appears as a trace tagged `evals`, named by case. It shows the backend's calls, not the websocket turn, so the 1.2s pacing the board used to pay and the render time are still the harness's own numbers.
