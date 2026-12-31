# Decisions: runtime configuration

Explanation. Each entry is one decision and the reason for it; a comment cites the number and stops. Index: [decisions.md](../decisions.md). The variables themselves are in [configuration.md](../../reference/configuration.md).

### D14 Backend and frontend use separate environment prefixes

`BE_*` and `FE_*` cannot collide, so changing one server's port never moves the other. Resolution lives in `resolve_bind` in `libs/teacher_ai_core`, which is unit-tested, rather than in a `main` block.

### D15 `PORT` beats `BE_PORT` on Cloud Run, and loses to it everywhere else

Cloud Run injects `PORT` and it is the real port the platform routed to, so a stale `BE_PORT` left in a shell or a `.env` must not shadow it. Locally the developer's `BE_PORT` is the deliberate choice and wins. Empty values are skipped rather than parsed.

### D16 Vite never reads `PORT`

The variable exists for the backend on Cloud Run. A dev server that also honoured it would move to the backend's port whenever the two ran in one shell.

### D17 CORS defaults are extended, not replaced

`CORS_ORIGINS` appends to the Vite and Firebase origins, so a custom port or DNS name needs one variable and not an edit to `standalone.py`.

### D18 The system prompt is resolved from the package, not the working directory

`teacher_ai/standalone.py` builds `SYSTEM_PROMPT_PATH` from `__file__`, so `just dev-backend`, a bare `python teacher_ai.py` from `projects/backend`, and the container all read the same file. `open("System_Prompt.md")` worked only when the caller happened to be in the right directory.

### D19 Settings and sessions live in `~/.teacher-ai-explainer/`

Outside the checkout, because they survive a `git clean` and a container rebuild, and because two checkouts of the repo would otherwise disagree about which session the user is in.
