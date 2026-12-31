# utils

Reference for the repo tooling. It is a unit, not a package: it publishes nothing and is installed by nobody, but it is locked, linted and tested like everything else ([D3](../docs/explanation/decisions/repository-layout.md)).

Run every script from `utils/`, or through `just`.

| Script | Does | Exit 1 means |
|---|---|---|
| `check_layout.py <root>` | Checks the shelf rules, one annotation per violation | The layout drifted |
| `check_docs.py <root>` | Checks one-line comments, one-line docstrings, the 2,000-word budget | A documentation rule broke |
| `sync_requirements.py [unit ...]` | Rewrites `requirements.txt` from a unit's top-level pins | An exception |
| `audit_scan.py <scan> -- <command>` | Runs a scanner and annotates its findings | Only a misconfigured invocation |
| `annotate.py` | Library: `error`, `warning`, `notice`, `run`, `tool`, `relative` | — |
| `audit_scans.py` | Library: one pure parser per tool | — |

The variable table and the exit codes are [annotations.md](../docs/reference/annotations.md).

## `check_layout.py`

| Rule | Fails when |
|---|---|
| Three shelves | `libs/`, `projects/` or `utils/` is missing |
| One language per unit | A directory has both manifests |
| One unit, one level down | A unit is nested, or a shelf child has no manifest |
| Lock file committed | `uv.lock` or `package-lock.json` is missing |
| Manifests complete | `[project]` lacks `name`, `version` or `requires-python`, or `dev` lacks `pytest`/`ruff` |
| Libs at the bottom | A file under `libs/` imports a package owned by a project |
| Root allow-list | A top-level entry is not a shelf or in `ROOT_FILES` |

## `check_docs.py`

| Rule | Fails when |
|---|---|
| Comment is one line | Consecutive comment lines in any tracked language |
| Docstring is one line | A triple-quoted docstring spanning more than a line |
| Reading budget | A Markdown document over 2,000 words |

A shebang and a tool directive (`eslint-…`, `noqa`, `nosec`, `type: ignore`) are exempt: each has to occupy a line of its own. Generated directories (`.venv`, `node_modules`, `dist`) and `openspec/` are skipped. Both scripts annotate the file and line to change, and say so on a plain terminal too ([D13](../docs/explanation/decisions/documentation.md)).

## `sync_requirements.py`

Writes `[project].dependencies` verbatim, one per line, and omits anything resolved by path through `[tool.uv.sources]`: a path dependency has no index version to audit, and naming one makes `pip-audit -r` fail before it scans ([D28](../docs/explanation/decisions/annotations.md)). Defaults to `projects/backend`.

## `audit_scan.py` and `audit_scans.py`

```sh
uv run --locked python audit_scan.py pip-audit -- -r ../projects/backend/requirements.txt --format json
uv run --locked python audit_scan.py npm -- audit --json --prefix ../projects/frontend --audit-level=none
uv run --locked python audit_scan.py bandit -- -r ../libs ../projects/backend -f json
uv run --locked python audit_scan.py trufflehog -- git --json file://$PWD
```

The scan name selects both the binary and the parser, so the arguments after `--` are the tool's own. A parser returns `[]` for "read it, found nothing" and `None` for "could not read it", which is the difference between a clean audit and a broken one ([D23](../docs/explanation/decisions/annotations.md)).

## Tests

```sh
uv run --locked pytest -v
```

Every rule above has a failing fixture. `conftest.py` puts `utils/` on `sys.path` so the scripts import as modules.
