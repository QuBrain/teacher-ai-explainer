# Decisions: backend and tooling

Explanation. Each entry is one decision and the reason for it; a comment cites the number and stops. Index: [decisions.md](../decisions.md).

### D35 Two backend entrypoints, one default

`teacher_ai.py --mode standalone|mcp` defaults to standalone, which calls the model itself through LiteLLM and needs only `LLM_PROVIDER` and `LLM_API_KEY`. `projects/backend/main.py` is the legacy Vertex AI server, kept so a deployment that already uses it keeps working. MCP mode is declared and not implemented; it exits 1 with a message rather than pretending.

### D36 LiteLLM telemetry is disabled at import

`standalone.py` sets `LITELLM_TELEMETRY=False` before importing `litellm`, so nothing is sent off the machine and no first-run prompt appears.

### D37 The lib has no runtime dependency

`libs/teacher_ai_core` imports only the standard library: `resolve_bind`, `SessionManager`, `Settings`. No FastAPI, no LiteLLM. That is what keeps it importable by a test, a script, or the planned MCP server without dragging a server along.

### D38 Session state is SQLite in WAL mode with foreign keys on

`SessionManager` keeps one connection per thread, enables WAL so a read does not block a write, and turns foreign keys on so deleting a session deletes its nodes and edges. `INSERT OR IGNORE` on nodes and edges makes a replayed model response harmless.
