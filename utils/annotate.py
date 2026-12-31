"""Surface script failures as build-log annotations, but only where that syntax is understood.

GitHub Actions reads `::error file=app.py,line=3::message` out of stdout and turns it into an
inline annotation on the diff, with a file and a line. No other runner does, so the syntax is
kept in this one module instead of being sprinkled through the scripts, and it stays silent
unless GitHub's runner is the one executing us.

Enablement is environment-driven, not import-driven:

    GITHUB_ACTIONS=true   GitHub's runner sets this; annotations switch on.
    ANNOTATIONS=on|off    Explicit override, either way, on any runner.

With neither set, annotations stay off, so a developer's terminal is never littered with
syntax only GitHub understands.

Call sites therefore read as plain statements with no conditionals:

    annotate.error("libs/core/x.py may not import 'backend'", file="libs/core/x.py", line=3)

and produce nothing at all on a developer's machine or a non-GitHub runner. Keep the human
readable `print` next to each annotation: annotations are a CI affordance, not a replacement
for output a person can read in a terminal.
"""

from __future__ import annotations

import os
import subprocess
import sys
import traceback
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

# Workflow commands escape data differently from properties: a message may contain ':' and ','
# freely, while a property value must encode them or it would split the command's header.
_DATA_ESCAPES = {"%": "%25", "\r": "%0D", "\n": "%0A"}
_PROPERTY_ESCAPES = {**_DATA_ESCAPES, ":": "%3A", ",": "%2C"}

_TRUTHY = {"1", "true", "yes", "on"}
_FALSY = {"0", "false", "no", "off"}


def _escape(value: str, escapes: dict[str, str]) -> str:
    # '%' must be encoded first, or it would corrupt the codes substituted afterwards.
    for character, code in escapes.items():
        value = value.replace(character, code)
    return value


def enabled() -> bool:
    """True when annotations are wanted, and the runner is one that consumes the syntax.

    ANNOTATIONS is an override in both directions. GITHUB_ACTIONS alone still gates the
    output, because the syntax only means something to a GitHub runner: setting
    ANNOTATIONS=on on GitLab prints harmless text, nothing more.
    """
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
    """Run a script entrypoint, turning an unexpected exception into an annotation.

    The traceback still goes to stderr — GitHub shows raw output too — but the annotation is
    what makes the failure visible on the run summary instead of buried in an expander.
    """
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
    """Run an external scanner and turn its output into annotations.

    `parse` receives the scanner's stdout and returns the annotations to emit. The scanner's
    own output is echoed first so the step log reads as it would without this wrapper, and so
    a parser bug cannot hide information.

    Pass `echo=False` for a tool whose output may contain the secret it found. A workflow log
    on a public repo is public, and echoing a matched credential is how an audit turns into
    the leak it was meant to catch.

    The return value is the scanner's own exit code, exactly as if it had run directly: the
    wrapper changes how findings are presented, never whether the step passes. A scanner that
    cannot be executed annotates an error and returns 127, matching a shell.
    """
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
        # GitHub only parses a command that starts a line, and tools like bandit emit JSON with
        # no trailing newline, which would glue the first annotation onto the last '}'.
        if not completed.stdout.endswith("\n"):
            sys.stdout.write("\n")
        sys.stdout.flush()

    for annotation in parse(completed.stdout):
        annotation.emit()
    return completed.returncode
