# projects/backend

Reference for the server. How to run it is [develop-locally.md](../../docs/how-to/develop-locally.md); the variables are [configuration.md](../../docs/reference/configuration.md).

A deployable unit: FastAPI over WebSocket, one reasoning node per model function call. It depends on `libs/teacher_ai_core` by path and nothing depends on it.

## Entry points

| File | Mode | Needs |
|---|---|---|
| `teacher_ai.py` | Standalone (default): the server calls the LLM through LiteLLM | `LLM_PROVIDER`, `LLM_API_KEY` |
| `teacher_ai.py --mode mcp` | Not implemented; exits 1 | — |
| `main.py` | Legacy: Vertex AI Gemini | `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION` |

## WebSocket protocol at `/ws/reason`

The client sends plain text for a question, or JSON for a control message.

| Direction | Message | Meaning |
|---|---|---|
| in | `<question text>` | A new question. |
| in | `{"type": "probe", "parent_id": "...", "content": "..."}` | Ask about one node; the reply is forced to `Alternative` on that parent. |
| in | `{"type": "cancel"}` | Stop the inference in flight. |
| out | `{"id", "label", "content", "node_type", "parent_id"}` | One reasoning node. |
| out | `{"type": "cancelled"}` | The inference stopped. |

`GET /` returns `{"status": "Professor is in"}`; there is no other HTTP surface.

Node types: `Given`, `Objective`, `Principle`, `Derivation`, `Self-Correction`, `Alternative`, `Final Answer`.

## Why the shape is this way

- **The system prompt is read from the package, not the working directory.** `SYSTEM_PROMPT_PATH` is built from `__file__`, so the server reads `System_Prompt.md` wherever it is started from ([D18](../../docs/explanation/decisions/configuration.md)).
- **A cancel message is honoured mid-stream.** Inference runs as a task, so `{"type":"cancel"}` cancels it instead of queueing behind it.
- **Every node is persisted before it is sent.** `SessionManager` writes the node and its edge, so a dropped connection loses the display and not the session ([D38](../../docs/explanation/decisions/backend.md)).
- **The pin list is generated.** `requirements.txt` mirrors `[project].dependencies` and is never hand-edited ([D28](../../docs/explanation/decisions/annotations.md)).
- **Telemetry is off before the import.** `LITELLM_TELEMETRY=False` is set above `from litellm import completion` ([D36](../../docs/explanation/decisions/backend.md)).

## Tests

```sh
uv run --locked pytest -v
```

`tests/test_websocket.py` drives the socket with LiteLLM mocked. `test_adversarial.py` and `test_edge_cases.py` cover injection, oversized payloads, malformed JSON and concurrent clients. `test_smoke.py` checks both apps import.
