## Context

A turn today is driven through `TestClient` and a real websocket: `harness.run_turn` imports `teacher_ai.standalone`, reloads it so its env is re-read, patches `standalone.completion` with a recorder, connects to `/ws/reason`, sends the prompt, and reads nodes until the socket goes quiet. The server is in-process, so this is not IPC in the usual sense, but it is an HTTP and websocket surface that exists only to be measured through.

Two costs follow. The measured thing is a request loop, so a failure at the transport layer (`no nodes received`) is indistinguishable from a model that answered in prose. And the sampling the harness wants to apply has to be smuggled past the server, which builds its own call kwargs.

## Goals

- The code that runs in production is the code a measurement runs.
- A caller supplies the completion callable and the sampling; neither is a global.
- No HTTP, no websocket, no subprocess between the harness and the loop.
- The cancel path keeps working, including the race it exists for.

## Decisions

### The loop becomes a generator

```python
# teacher_ai/turn.py
Event = dict[str, object]

def run_turn(
    messages: list[dict],
    *,
    complete=completion,
    model: str,
    api_key: str | None,
    api_base: str | None,
    timeout: int,
    sampling: dict[str, object] | None = None,
    is_probe: bool = False,
    parent_id: str | None = None,
    on_node: Callable[[dict], None] | None = None,
) -> Iterator[Event]:
    """Yields one node per rendered step; the caller owns the socket (D52)."""
```

The four socket calls in `standalone.py` become: `receive_text` stays in the endpoint, `send_json(node_data)` becomes a yield, `send_json({"type": "cancelled"})` stays in the endpoint's `CancelledError` handler, and the `except Exception` wrapper stays where it is.

`session_mgr.add_node` and `add_edge` move with the loop. They write to SQLite, not to the socket, and leaving them behind would make the measured path differ from the shipped one.

**Rejected**: a callback per node instead of a generator. A generator hands control back to the caller between events, which is what lets the endpoint's `asyncio` task be cancelled mid-turn and what lets the harness stop reading without unwinding a stack.

**Rejected**: keeping `TestClient` and injecting sampling through an env var the server reads. It would put eval configuration into the product, and `importlib.reload` would still be needed to re-read it.

### Sampling is a parameter, not a constant

`temperature=0.1` in the kwargs becomes the default of a `sampling` mapping merged over `{}`. The server calls `run_turn` with no sampling and behaves exactly as today. The harness passes a variant's keys.

`max_calls` and the idle timeout stay in the harness. They are properties of a measurement, not of the server, and the server has no equivalent.

### A variant is a named block in `models.toml`

```toml
[[variant]]
name = "greedy"
temperature = 0.0
seed = 42

[[variant]]
name = "varied"
temperature = 0.7
top_p = 0.9
repeat_penalty = 1.3
num_ctx = 8192
```

`model_settings(settings, model, variant=None)` merges `[defaults]` ← `[model."<name>"]` ← variant. A variant names only what it changes. `max_calls` and `judge_max_calls` stay model-level keys; a variant that set them would be changing the budget, not the sampling, and the two are reported differently.

The label becomes `<model>--<variant>`, so `ollama-gemma4-cloud--greedy.json`. Without a variant the label is unchanged, so existing result files keep their names.

### `ollama/` does not send tools, and that is not this ticket

Measured 2026-01-01 against a recording server: `ollama/<model>` posts to `/api/generate` with `prompt` and `format: "json"`; `ollama_chat/<model>` posts to `/api/chat` with `messages` and a real `tools` array. Every stored result used the first.

This ticket makes that fact testable and lets a variant select the route, because the route is part of the model string. It does not change the default, because changing it changes what every number in `results/` means, and that is a decision with its own evidence. Recorded here so the next person does not re-derive it.

## Risks

- **The refactor touches the shipped server.** `tests/test_websocket.py` and `tests/test_adversarial.py` drive the endpoint through `TestClient` and must pass unchanged; if they do not, the generator has changed the contract rather than extracted it.
- **A generator that is not consumed does nothing.** The endpoint must iterate it inside the task it cancels, not after. The cancel test covers this: a cancelled turn must still send `cancelled`.
- **Per-model caps become live.** gemma4's cap rises from 30 to 50 and gpt-oss:120b's from 30 to 25, so a rerun is not comparable with a stored result. That is the point, and the variant in the filename is what makes it visible.

## Migration

Result files are git-ignored and not a contract, but a stored file without `variant` or `sampling` is indistinguishable from one where the default applied. `report_from_results.py` treats a missing `sampling` as unknown and prints `—`, not the current defaults.
