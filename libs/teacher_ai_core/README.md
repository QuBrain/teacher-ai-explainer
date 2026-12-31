# libs/teacher_ai_core

Reference for the shared library. It imports only the standard library: no FastAPI, no LiteLLM, no server ([D37](../../docs/explanation/decisions/backend.md)). A project may import it; it may never import a project.

| Module | Exports | Used by |
|---|---|---|
| `config` | `resolve_bind(env=None) -> (host, port)`, `DEFAULT_HOST` | both backend entry points |
| `session_manager` | `SessionManager` | the standalone backend |
| `settings` | `Settings`, `SETTINGS_PATH` | the standalone backend |

## `resolve_bind`

```python
host, port = resolve_bind()          # reads os.environ
host, port = resolve_bind({"BE_PORT": "9000"})   # reads the mapping you pass
```

Port order is `PORT`, `BE_PORT`, `8000` when `K_SERVICE` is set, and `BE_PORT`, `PORT`, `8000` otherwise. `BE_HOST` selects the interface, defaulting to `0.0.0.0`. An empty value is skipped, never parsed. Why the order flips is [D15](../../docs/explanation/decisions/configuration.md); the variables are in [configuration.md](../../docs/reference/configuration.md).

## `SessionManager`

```python
sessions = SessionManager()          # ~/.teacher-ai-explainer/sessions.db
sessions = SessionManager(path)      # any path, which is how the tests isolate
```

| Method | Returns |
|---|---|
| `create_session(title)` | the new session |
| `get_session(id)` | the session, or `None` |
| `list_sessions()` | every session with `node_count`, newest first |
| `rename_session(id, title)` | whether a row changed |
| `delete_session(id)` | whether a row was deleted; nodes and edges go with it |
| `add_node(...)`, `add_edge(...)` | always `True`; duplicates are ignored |
| `get_nodes(id)`, `get_edges(id)` | the graph for one session |
| `get_full_graph(id)` | session, nodes and edges, or `None` |

One SQLite connection per thread, WAL journal mode, foreign keys on, and `INSERT OR IGNORE` so a replayed model response is harmless ([D38](../../docs/explanation/decisions/backend.md)).

## `Settings`

```python
settings = Settings()                # ~/.teacher-ai-explainer/settings.json
settings.get("last_session_id")      # key, with the default's fallback
settings.set("last_session_id", id)  # writes immediately
```

Keys: `last_session_id`, `ws_port`, `browser_auto_launch`. A malformed file is treated as empty rather than fatal.

## Tests

```sh
uv run --locked pytest -v
```
