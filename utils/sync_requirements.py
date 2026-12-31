"""Regenerate requirements.txt for a Python unit from its explicit top-level dependencies.

requirements.txt mirrors only what is declared in [project].dependencies of a unit's
pyproject.toml — it is not a full export of the lock file (uv.lock is the resolved lock).
This keeps the two files from drifting without pulling in transitive dependencies, and gives
the security audit a stable, human-readable list to scan per unit.

Dependencies resolved by path via [tool.uv.sources] are omitted. They are not on an index, so
they have no version to audit, and naming one in the file makes `pip-audit -r` fail on
"no matching distribution" — which, behind `continue-on-error`, reads as a passing audit.

Usage: python utils/sync_requirements.py [unit-dir ...]   (default: projects/backend)
"""

import re
import sys
import tomllib
from pathlib import Path

import annotate

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_UNITS = ["projects/backend"]

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def _normalize(name: str) -> str:
    """Compare dependency names the way PEP 503 does: case- and separator-insensitive."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _requirement_name(requirement: str) -> str | None:
    """The distribution name a requirement string asks for, or None if it cannot be read."""
    match = _NAME.match(requirement.strip())
    return match.group(0) if match else None


def _workspace_sources(config: dict) -> set[str]:
    """Normalized names of dependencies resolved by path, i.e. not published to an index."""
    sources = config.get("tool", {}).get("uv", {}).get("sources", {})
    return {_normalize(name) for name, source in sources.items()
            if isinstance(source, dict) and "path" in source}


def sync(unit: Path) -> int:
    config = tomllib.loads((unit / "pyproject.toml").read_text())
    dependencies = config.get("project", {}).get("dependencies", [])
    workspace = _workspace_sources(config)

    lines, skipped = [], []
    for dep in dependencies:
        name = _requirement_name(dep)
        if name is not None and _normalize(name) in workspace:
            skipped.append(name)
            continue
        lines.append(dep.strip())

    (unit / "requirements.txt").write_text("\n".join(lines) + "\n")
    relative = unit.relative_to(ROOT) if unit.is_relative_to(ROOT) else unit
    print(f"{relative}/requirements.txt: {len(lines)} top-level dependencies")
    if skipped:
        print(f"{relative}: skipped workspace path dependencies: {', '.join(skipped)}")
        annotate.notice(
            f"omitted path dependency from the pin list: {', '.join(skipped)} "
            "(not on an index, so pip-audit cannot audit it)",
            title="sync_requirements",
            file=f"{relative}/pyproject.toml")
    return len(lines)


def main(argv: list[str] | None = None) -> int:
    args = (argv or sys.argv[1:]) or DEFAULT_UNITS
    for name in args:
        sync((ROOT / name).resolve())
    return 0


if __name__ == "__main__":
    sys.exit(annotate.run(main))
