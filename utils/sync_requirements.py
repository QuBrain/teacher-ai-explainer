"""Rewrite requirements.txt from a unit's top-level pins, omitting path dependencies."""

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
