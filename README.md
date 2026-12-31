# Teacher AI Explainer

A whiteboard for STEM explanations. Instead of a wall of text, the model builds a graph: one node per reasoning step, joined to the step that caused it, so you can see how an answer was reached.

Ask a question, and a **Given** node appears, then a **Principle**, then each **Derivation**, any **Self-Correction**, and the **Final Answer**. Click `?` on any node to ask about that step alone.

## Start here

- Never run it before: [docs/tutorials/from-nothing.md](docs/tutorials/from-nothing.md).
- Want it running locally: [docs/how-to/develop-locally.md](docs/how-to/develop-locally.md).
- Changing the code: [AGENTS.md](AGENTS.md) for the rules, then the unit you are touching.
- Asking why it is shaped this way: [docs/explanation/decisions.md](docs/explanation/decisions.md).

## Repository layout

Four top-level directories, three of them code shelves. A **unit** is a directory that owns a manifest and a committed lock file, and every unit builds, lints and tests on its own.

| Directory | Is | Contains |
|---|---|---|
| `libs/` | Reusable Python, no server and no LLM | `teacher_ai_core`: bind resolution, session store, settings |
| `projects/` | Deployable units | `backend` (FastAPI + LiteLLM), `frontend` (React + Vite) |
| `utils/` | Repo tooling, not a package | Layout and documentation checks, pin-list sync, audit wrappers |
| `docs/` | Documentation | Reference, how-to, explanation, tutorial |

A lib may never import a project. `just check` enforces the layout and the documentation rules, and the `Layout` CI job fails a pull request that drifts.

## Everyday commands

```sh
just              # list every recipe
just bootstrap    # check the toolchain, then install
just dev          # backend :8000 and frontend :5173
just test         # what CI runs: layout, docs, lint, all tests, frontend build
just check        # layout and documentation rules only
just audit        # pip-audit and bandit
just lock         # re-lock every Python unit, refresh requirements.txt
```

Set `LLM_PROVIDER` and `LLM_API_KEY` before starting the backend. Every variable is in [docs/reference/configuration.md](docs/reference/configuration.md); `.env.example` shows them together.

## Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI + WebSocket + LiteLLM, so any provider works; Vertex AI Gemini on the legacy entry point |
| Frontend | React 19 + ReactFlow, laid out with dagre |
| Math | KaTeX through remark-math and rehype-katex |
| Persistence | SQLite for sessions, JSON for settings, both under `~/.teacher-ai-explainer/` |

## Status

A prototype built for CS598 (Human Computer Interaction and AI Agents) at Boston University. Bring-your-own-key works today. Still to come: MCP mode, subjects beyond STEM, and smoother animation.
