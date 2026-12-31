# Configuration reference

Reference. Every environment variable the two servers read. Why the precedence is this way is [D14–D19](../explanation/decisions/configuration.md).

Copy `.env.example` to `.env`; the `justfile` loads it automatically.

## LLM provider (backend, standalone mode)

| Variable | Default | Purpose |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | LiteLLM provider prefix: `gemini`, `openai`, `anthropic`, `ollama`. |
| `MODEL_NAME` | `gemini-2.5-pro` | Model within that provider. |
| `LLM_API_KEY` | unset | Provider key. Not needed for a local Ollama. |
| `LLM_URL` | unset | Custom API base, for Ollama or an OpenAI-compatible server. |
| `LLM_TIMEOUT` | `120` | Request timeout in seconds. |

The backend composes `f"{LLM_PROVIDER}/{MODEL_NAME}"` and passes it to LiteLLM.

## Backend server

| Variable | Default | Purpose |
|---|---|---|
| `BE_PORT` | `8000` | Backend port when not on Cloud Run. |
| `PORT` | unset | Cloud Run's port. Wins over `BE_PORT` when `K_SERVICE` is set. |
| `BE_HOST` | `0.0.0.0` | Bind address. `127.0.0.1` keeps it local. |
| `CORS_ORIGINS` | unset | Comma-separated extra origins, added to the defaults. |
| `K_SERVICE` | set by Cloud Run | Signals a deployment, which flips the port precedence. |

`resolve_bind` in `libs/teacher_ai_core/teacher_ai_core/config.py` reads these. Resolution order:

- On Cloud Run, when `K_SERVICE` is set: `PORT`, then `BE_PORT`, then `8000`.
- Otherwise: `BE_PORT`, then `PORT`, then `8000`.

An empty value is skipped, never parsed as zero.

The legacy server in `projects/backend/main.py` reads `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION` instead, and refuses to start without them.

## Frontend dev server

| Variable | Default | Purpose |
|---|---|---|
| `FE_PORT` | `5173` | Vite port. |
| `FE_HOST` | `localhost` | Bind address. `0.0.0.0` in the dev container. |
| `FE_ALLOWED_HOSTS` | unset | Comma-separated Host headers Vite accepts, for a custom DNS name. |

Vite never reads `PORT` ([D16](../explanation/decisions/configuration.md)). `vite.config.ts` reads these three and nothing else.

## Files the servers write

| Path | Written by | Contents |
|---|---|---|
| `~/.teacher-ai-explainer/sessions.db` | `SessionManager` | Sessions, nodes, edges (SQLite). |
| `~/.teacher-ai-explainer/settings.json` | `Settings` | `last_session_id`, `ws_port`, `browser_auto_launch`. |

Both are outside the checkout so a `git clean`, a rebuild, or a second checkout cannot lose them ([D19](../explanation/decisions/configuration.md)).
