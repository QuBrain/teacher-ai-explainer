# Decisions: repository layout

Explanation. Each entry is one decision and the reason for it; code cites the number and stops. Index: [decisions.md](../decisions.md).

### D1 Three shelves, and `libs/` is the bottom

Code lives under `libs/`, `projects/` or `utils/`. A project may import a lib; a lib may never import a project. The rule is one sentence long, which is why it survives review, and `utils/check_layout.py` parses imports so the graph cannot invert quietly.

### D2 One language per unit

A directory with both `pyproject.toml` and `package.json` would force CI to guess which toolchain owns it. Split it into two units.

### D3 One unit, one level below its shelf

A unit owns a manifest and a committed lock file. The fixed depth is what lets CI, `just` and `check_layout.py` find every unit without a registry. `utils/` is the exception: the shelf is the unit, because repo tooling has no reason to multiply.

### D4 Nothing at the repo root but the shelves and an allow-list

`ROOT_FILES` in `check_layout.py` names what may sit beside the shelves, and `FORBIDDEN_ROOT_FILES` names the files that used to sit there. A root manifest is how a monorepo rots: it becomes the stale second source of truth for every unit at once.

### D5 No uv workspace and no npm workspace

A uv workspace forces every Python unit onto one lock file and one resolution, which defeats isolating them. An npm workspace adds a root `package.json`. Each Python unit is its own uv project, and the backend consumes the lib by path, so `cd projects/backend && uv sync` is self-contained.

### D6 `utils/` is the escape hatch

Repo glue is neither a package nor a library, so it goes in `utils/`. If it exists only to keep the monorepo honest, it belongs there.

### D7 `docs/` sits at the root, outside the shelves

Documentation is not code, is not buildable, and has no lock file, so it cannot be a unit. `check_layout.py` allows the directory by name and `check_docs.py` checks its contents against the documentation rules ([D13](documentation.md)).
