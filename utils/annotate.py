"""Emit GitHub workflow-command annotations, silent anywhere else (see utils/README.md)."""

from __future__ import annotations

import os
import subprocess
import sys
import traceback
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

# Property values need ':' and ',' escaped; message data does not.
_DATA_ESCAPES = {"%": "%25", "\r": "%0D", "\n": "%0A"}
_PROPERTY_ESCAPES = {**_DATA_ESCAPES, ":": "%3A", ",": "%2C"}

_TRUTHY = {"1", "true", "yes", "on"}
_FALSY = {"0", "false", "no", "off"}


def _escape(value: str, escapes: dict[str, str]) -> str:
    """'%' is encoded first, or it would corrupt the codes substituted after it."""
    for character, code in escapes.items():
        value = value.replace(character, code)
    return value


def enabled() -> bool:
    """True when annotations are wanted and the runner consumes the syntax (see utils/README.md)."""
    override = os.environ.get("ANNOTATIONS", "").strip().lower()
    if override in _FALSY:
        return False
    if override in _TRUTHY:
        return os.environ.get("GITHUB_ACTIONS", "").strip().lower() in _TRUTHY | {"on"}
    return os.environ.get("GITHUB_ACTIONS", "").strip().lower() in _TRUTHY


def command(
    kind: str,
    message: str,
    *,
    title: str | None = None,
    file: str | Path | None = None,
    line: int | None = None,
    end_line: int | None = None,
    column: int | None = None,
) -> None:
    """Emit one workflow command. A no-op unless `enabled()`."""
    if not enabled():
        return

    properties: list[str] = []
    if title:
        properties.append(f"title={_escape(str(title), _PROPERTY_ESCAPES)}")
    if file is not None:
        properties.append(f"file={_escape(str(file), _PROPERTY_ESCAPES)}")
    if line is not None:
        properties.append(f"line={line}")
    if end_line is not None:
        properties.append(f"endLine={end_line}")
    if column is not None:
        properties.append(f"col={column}")

    header = f" {','.join(properties)}" if properties else ""
    print(f"::{kind}{header}::{_escape(str(message), _DATA_ESCAPES)}", flush=True)


def error(message: str, **fields) -> None:
    """Something that fails the build."""
    command("error", message, **fields)


def warning(message: str, **fields) -> None:
    """Something a human should look at, but that does not fail the build."""
    command("warning", message, **fields)


def notice(message: str, **fields) -> None:
    """Something worth stating on a green run."""
    command("notice", message, **fields)


def relative(path: str | Path, root: Path) -> str:
    """A workspace-relative POSIX path, which is what GitHub resolves annotations against."""
    given = Path(path)
    resolved = given if given.is_absolute() else (root / given)
    return resolved.relative_to(root).as_posix() if resolved.is_relative_to(root) else str(path)


def run(script: Callable[[Sequence[str] | None], int], argv: Sequence[str] | None = None) -> int:
    """Run a script entrypoint, turning an unexpected exception into an annotation."""
    try:
        return script(argv) or 0
    except Exception as exc:
        error(f"{type(exc).__name__}: {exc}")
        traceback.print_exc(file=sys.stderr)
        return 1


@dataclass(frozen=True)
class Annotation:
    level: str  # "error" | "warning" | "notice"
    message: str
    file: str | None = None
    line: int | None = None
    title: str | None = None

    def emit(self) -> None:
        command(self.level, self.message, title=self.title, file=self.file, line=self.line)


def tool(argv: Sequence[str], *, title: str,
         parse: Callable[[str], Sequence[Annotation]],
         echo: bool = True) -> int:
    """Run an external scanner, echo or suppress its stdout, and emit what `parse` returns."""
    try:
        completed = subprocess.run(argv, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        error(f"{title}: command not found: {argv[0]}")
        return 127

    if completed.stderr:
        sys.stderr.write(completed.stderr)
        sys.stderr.flush()
    if echo and completed.stdout:
        sys.stdout.write(completed.stdout)
        # A command is parsed only at the start of a line; bandit's JSON has no final newline.
        if not completed.stdout.endswith("\n"):
            sys.stdout.write("\n")
        sys.stdout.flush()

    for annotation in parse(completed.stdout):
        annotation.emit()
    return completed.returncode
