"""Deterministic checks for the repository layout.

The repo has exactly three top-level code shelves:

  libs/       reusable units; may not depend on anything in projects/
  projects/   deployable units; may depend on libs/
  utils/      repo maintenance tooling that is neither a package nor a library

A unit is a directory owning a manifest (``pyproject.toml`` or ``package.json``), one level
below libs/ or projects/. utils/ is the exception: the shelf is itself the single unit,
because repo tooling has no reason to multiply. Keeping "one manifest per unit, at a fixed
depth, with a committed lock file" is what lets each unit be built, linted, and tested in
isolation, and it stops the repo drifting back to a flat checkout.

Run with ``python utils/check_layout.py`` (or ``just check``). Exits non-zero on violation.
Violations are emitted as annotations (see utils/annotate.py) so a red check points at the
offending file and line, not just at the job.
"""

from __future__ import annotations

import ast
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

import annotate

SHELVES = ("libs", "projects", "utils")


@dataclass(frozen=True)
class Violation:
    """A layout problem, plus the file and line a CI annotation should point at."""

    message: str
    file: str | None = None
    line: int | None = None

    def __str__(self) -> str:
        return self.message

# Top-level entries that are allowed to exist alongside the shelves. Anything else is code
# that belongs inside a unit, or a manifest that should have moved with it.
ROOT_FILES = {
    ".devcontainer",
    ".dockerignore",
    ".env.example",
    ".gitattributes",
    ".github",
    ".gitignore",
    ".nvmrc",
    ".python-version",
    "AGENTS.md",
    "README.md",
    "justfile",
    "openspec",
    "ruff.toml",
}

PYTHON_MANIFEST = "pyproject.toml"
NODE_MANIFEST = "package.json"
PYTHON_LOCK = "uv.lock"
NODE_LOCK = "package-lock.json"

# A flat-root checkout used to be the layout; these names must not come back.
FORBIDDEN_ROOT_FILES = {PYTHON_MANIFEST, NODE_MANIFEST, PYTHON_LOCK, NODE_LOCK, "requirements.txt"}

SKIP_DIRS = {".venv", "node_modules", "__pycache__", "dist", "build", ".git"}


def _is_unit(path: Path) -> bool:
    return (path / PYTHON_MANIFEST).exists() or (path / NODE_MANIFEST).exists()


def _units(root: Path) -> list[Path]:
    units = []
    for shelf in SHELVES:
        directory = root / shelf
        if not directory.is_dir():
            continue
        if _is_unit(directory):  # utils/ owns its own manifest
            units.append(directory)
            continue
        units.extend(d for d in sorted(directory.iterdir())
                     if d.is_dir() and _is_unit(d))
    return units


def _read_pyproject(unit: Path) -> dict:
    with (unit / PYTHON_MANIFEST).open("rb") as fh:
        return tomllib.load(fh)


def _location(unit: Path, name: str, root: Path | None = None) -> str:
    """Path of a manifest for annotation purposes: repo-relative when the root is known."""
    path = unit / name
    return annotate.relative(path, root) if root is not None else str(path)


def _manifest_line(manifest: Path, needle: str) -> int | None:
    """Line of the first occurrence of a section header, so an annotation lands somewhere real."""
    try:
        for number, text in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
            if text.strip() == needle:
                return number
    except OSError:
        return None
    return None


def _python_packages(unit: Path) -> list[str]:
    """Top-level importable package names a Python unit exposes."""
    config = _read_pyproject(unit)
    hatch = config.get("tool", {}).get("hatch", {}).get("build", {}).get("targets", {})
    return list(hatch.get("wheel", {}).get("packages", []))


def _python_sources(directory: Path):
    for path in directory.rglob("*.py"):
        if not any(part in SKIP_DIRS for part in path.parts):
            yield path


def check_python_unit(unit: Path, root: Path | None = None) -> list[Violation]:
    """A Python unit must be installable, testable, and lintable by CI without special cases."""
    manifest = _location(unit, PYTHON_MANIFEST, root)
    problems = []
    if (unit / NODE_MANIFEST).exists():
        return [Violation(
            f"{unit}: has both {PYTHON_MANIFEST} and {NODE_MANIFEST}; a unit is one language",
            file=manifest)]

    project = _read_pyproject(unit).get("project", {})
    for key in ("name", "version", "requires-python"):
        if key not in project:
            problems.append(Violation(
                f"{unit}: [project] is missing '{key}'", file=manifest,
                line=_manifest_line(unit / PYTHON_MANIFEST, "[project]")))
    dev = _read_pyproject(unit).get("dependency-groups", {}).get("dev", [])
    for tool in ("pytest", "ruff"):
        if not any(dep.split(">")[0].split("=")[0].strip() == tool for dep in dev):
            problems.append(Violation(
                f"{unit}: dev dependency group must include '{tool}'", file=manifest,
                line=_manifest_line(unit / PYTHON_MANIFEST, "[dependency-groups]")))
    if not (unit / PYTHON_LOCK).exists():
        problems.append(Violation(
            f"{unit}: {PYTHON_MANIFEST} has no committed {PYTHON_LOCK}", file=manifest))
    return problems


def check_node_unit(unit: Path, root: Path | None = None) -> list[Violation]:
    manifest = _location(unit, NODE_MANIFEST, root)
    problems = []
    if (unit / PYTHON_MANIFEST).exists():
        return [Violation(
            f"{unit}: has both {PYTHON_MANIFEST} and {NODE_MANIFEST}; a unit is one language",
            file=manifest)]
    if not (unit / NODE_LOCK).exists():
        problems.append(Violation(
            f"{unit}: {NODE_MANIFEST} has no committed {NODE_LOCK}", file=manifest))
    return problems


def check_root(root: Path) -> list[Violation]:
    problems = []
    for name in sorted(FORBIDDEN_ROOT_FILES):
        if (root / name).exists():
            problems.append(Violation(
                f"{name}: lives at the repo root; move it into a unit under {SHELVES}",
                file=_location(root, name, root)))
    for entry in sorted(root.iterdir()):
        if entry.name.startswith(".") or entry.name in SHELVES or entry.name in ROOT_FILES:
            continue
        problems.append(Violation(
            f"{entry.name}: unexpected top-level entry; code belongs in libs/, "
            "projects/, or utils/"))
    return problems


def check_shelf_shape(root: Path) -> list[Violation]:
    problems = []
    for shelf in SHELVES:
        if not (root / shelf).is_dir():
            problems.append(Violation(
                f"{shelf}/: missing (the repo has exactly these three code shelves)"))
            continue
        if _is_unit(root / shelf):
            continue
        for child in sorted((root / shelf).iterdir()):
            if not child.is_dir() or child.name.startswith(".") or child.name in SKIP_DIRS:
                continue
            if not _is_unit(child):
                problems.append(Violation(
                    f"{shelf}/{child.name}: no {PYTHON_MANIFEST} or {NODE_MANIFEST}; "
                    "every directory under a shelf is a unit"))
                continue
            for nested in child.iterdir():
                if nested.is_dir() and _is_unit(nested):
                    problems.append(Violation(
                        f"{nested}: units sit one level below a shelf, not nested"))
    return problems


def _imported_modules(source: Path) -> dict[str, int]:
    """Top-level module name -> first line importing it (AST, so comments/strings are ignored)."""
    try:
        tree = ast.parse(source.read_text(encoding="utf-8"))
    except SyntaxError:
        return {}
    names: dict[str, int] = {}
    for node in ast.walk(tree):
        found: list[str] = []
        if isinstance(node, ast.Import):
            found = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found = [node.module.split(".")[0]]
        for name in found:
            names.setdefault(name, node.lineno)
    return names


def check_libs_are_self_contained(root: Path) -> list[Violation]:
    """libs/ is the bottom of the dependency graph: it may not reference a project."""
    problems = []
    project_packages = {
        package: project
        for project in (root / "projects").iterdir() if _is_unit(project)
        if (project / PYTHON_MANIFEST).exists()
        for package in _python_packages(project)
    }
    for lib in (root / "libs").iterdir():
        if not _is_unit(lib) or not (lib / PYTHON_MANIFEST).exists():
            continue
        for source in _python_sources(lib):
            imports = _imported_modules(source)
            for name in sorted(imports.keys() & project_packages.keys()):
                problems.append(Violation(
                    f"{source.relative_to(root)}: libs/ may not import '{name}' "
                    f"(owned by {project_packages[name].relative_to(root)})",
                    file=annotate.relative(source, root), line=imports[name]))
    return problems


def check(root: Path) -> list[Violation]:
    problems = check_root(root) + check_shelf_shape(root) + check_libs_are_self_contained(root)
    for unit in _units(root):
        if (unit / PYTHON_MANIFEST).exists():
            problems += check_python_unit(unit, root)
        else:
            problems += check_node_unit(unit, root)
    return problems


def main(argv: list[str] | None = None) -> int:
    root = Path((argv or sys.argv[1:] or [Path(__file__).resolve().parent.parent])[0]).resolve()
    problems = check(root)
    if problems:
        print("Layout violations:\n")
        for problem in problems:
            print(f"  - {problem}")
            annotate.error(str(problem), title="Layout", file=problem.file, line=problem.line)
        print("\nSee AGENTS.md → Project structure for what each shelf is for.")
        return 1
    total = len(_units(root))
    print(f"Layout OK: {total} units across {'/ '.join(SHELVES)}")
    annotate.notice(f"{total} units across {'/ '.join(SHELVES)}")
    return 0


if __name__ == "__main__":
    sys.exit(annotate.run(main))
