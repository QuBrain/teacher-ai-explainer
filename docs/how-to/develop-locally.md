# Develop locally

How-to. Run the whole stack, or one unit, on your machine. For the structure behind it, read [AGENTS.md](../../AGENTS.md); for every variable, read [configuration.md](../reference/configuration.md).

## 1. Install the toolchain

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), [Node 22+](https://nodejs.org/) and [just](https://github.com/casey/just#installation), or Docker for the dev container.

```sh
just bootstrap   # checks the toolchain, then installs
```

`just install` alone syncs every unit from its own lock file. Nothing is installed at the repo root, because there is no root manifest.

## 2. Set your provider

```sh
cp .env.example .env
```

Set `LLM_PROVIDER` and `LLM_API_KEY` for a hosted provider, or point `LLM_PROVIDER=ollama` at a local model and leave the key empty. The `justfile` loads `.env` automatically. See [configuration.md](../reference/configuration.md) for the rest.

## 3. Run it

```sh
just dev            # backend :8000 and frontend :5173 together
just dev-backend    # backend only
just dev-frontend   # frontend only
```

Open <http://localhost:5173>. The frontend connects to a hardcoded Cloud Run URL, so to use your local backend, change the one `new WebSocket(...)` string in `projects/frontend/src/App.tsx` to `ws://localhost:8000/ws/reason` ([D31](../explanation/decisions/frontend.md)).

Ask a question and watch the graph build. Click `?` on a node to ask about that step alone.

## 4. Check your work

```sh
just test     # what CI runs: layout, documentation, lint, every unit's tests, frontend build
just check    # layout and documentation rules only
```

## Working on one unit

| Unit | From its directory |
|---|---|
| `projects/frontend` | `npm run dev`, `npm run test`, `npm run lint`, `npm run typecheck` |
| `projects/backend` | `uv run --locked pytest -v`, `uv run --locked uvicorn main:app --reload` |
| `libs/teacher_ai_core` | `uv run --locked pytest -v` |
| `utils` | `uv run --locked pytest -v` |

## Using the dev container instead

```sh
devcontainer up --workspace-folder .
devcontainer exec --workspace-folder . bash -lc 'just test'
```

The container pins Python 3.11, Node 22, uv and just, sets `FE_HOST=0.0.0.0`, forwards ports 8000 and 5173, and runs `setup.sh`, which calls `just install`.

## When a port is not what you expect

Backend ports resolve through `resolve_bind`; Vite reads only `FE_PORT`. If the backend ignores your number, check whether `K_SERVICE` is set in that shell, which means Cloud Run's `PORT` wins. The full precedence is in [configuration.md](../reference/configuration.md).
