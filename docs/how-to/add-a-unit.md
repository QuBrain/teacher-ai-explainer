# Add a unit

How-to. Add a new library or deployable project without breaking the layout rules. The reasoning is [D1–D6](../explanation/decisions/repository-layout.md).

## 1. Create the directory

```sh
mkdir libs/<name>          # reusable: no server, no LLM
# or
mkdir projects/<name>      # deployable
```

One unit per directory, exactly one level below its shelf. One language per unit: `pyproject.toml` with `uv.lock`, or `package.json` with `package-lock.json`, never both.

## 2. Give it a manifest and a lock file

For Python, from the new directory:

```sh
uv init --package --name <name>
uv add --dev pytest ruff
uv lock
```

For Node:

```sh
npm init -y
npm install          # writes package-lock.json
```

A Python unit must include `pytest` and `ruff` in its `[dependency-groups] dev` group, because `check_layout.py` requires them: CI lints and tests every unit the same way.

## 3. Depend downward only

A project may depend on a lib, by path:

```toml
[tool.uv.sources]
<lib> = { path = "../../libs/<lib>", editable = true }
```

A lib may not import from `projects/`. `check_layout.py` parses the imports and fails the build.

## 4. Wire it into the runner and CI

- Add a `just` recipe if the unit needs a command other than `uv run --locked pytest -v` or `npm run test`.
- Add a job to `.github/workflows/ci.yml`, with `working-directory` set to the unit and `cache-dependency-glob` set to its lock file.
- If it has runtime dependencies, add it to `utils/sync_requirements.py`'s `DEFAULT_UNITS` and run `just lock`.

## 5. Check

```sh
just check
```

`check_layout.py` reports a missing lock file, a nested unit, a second language, a root-level manifest, or a lib importing a project, each against the file that has to change.
