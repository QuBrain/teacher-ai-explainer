"""Fail the build on a multi-line comment or a document over the reading budget."""

from __future__ import annotations

import ast
import io
import re
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path

import annotate

MAX_WORDS = 2000
# AGENTS.md is read in fragments, not end to end, so it is outside the budget (utils/README.md).
BUDGET_EXEMPT = {"AGENTS.md"}
DOCUMENT_SUFFIXES = {".md"}
SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", "dist", "build",
             ".pytest_cache", ".ruff_cache", "site-packages", "openspec"}
COMMENT_SYNTAX = {
    "justfile": "#",
    ".py": "#",
    ".sh": "#",
    ".yml": "#",
    ".yaml": "#",
    ".toml": "#",
    ".ts": "//",
    ".tsx": "//",
    ".js": "//",
    ".mjs": "//",
    ".css": "//",
}


# A shebang, and comments a tool interprets, are not prose: each must stand on its own line.
SHEBANG = re.compile(r"^#!")
DIRECTIVE = re.compile(r"(eslint-|noqa|nosec|type:\s*ignore|pylint:|pragma:|shellcheck)")


@dataclass(frozen=True)
class Violation:
    """A documentation problem, plus the file and line a CI annotation should point at."""

    message: str
    file: str | None = None
    line: int | None = None

    def __str__(self) -> str:
        return self.message


def _files(root: Path, suffixes: set[str]):
    for path in sorted(root.rglob("*")):
        if not path.is_file() or (path.suffix not in suffixes and path.name not in suffixes):
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        yield path


def _is_comment(text: str, marker: str) -> bool:
    """A line that is a comment, ignoring a shebang, which no rule makes one line of."""
    stripped = text.strip()
    return stripped.startswith(marker) and stripped != marker and not SHEBANG.match(stripped)


def _is_own_line(text: str, marker: str) -> bool:
    """A directive a tool reads, which has to be the only thing on its line."""
    return bool(DIRECTIVE.search(text.split(marker, 1)[-1]))


def _runs(numbers: list[int]):
    """Consecutive line numbers, which is what a comment block looks like."""
    run: list[int] = []
    for number in numbers:
        if run and number != run[-1] + 1:
            yield run
            run = []
        run.append(number)
    if run:
        yield run


def _python_violations(path: Path, relative: str) -> list[Violation]:
    """Comment runs from the tokenizer, docstrings from the syntax tree."""
    violations = []
    source = path.read_text(encoding="utf-8", errors="replace")
    comments: list[int] = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.COMMENT and not token.string.startswith("#!"):
                comments.append(token.start[0])
    except (tokenize.TokenError, IndentationError):
        pass
    for run in _runs(comments):
        if len(run) > 1:
            violations.append(Violation(
                f"{relative}:{run[0]}: comment block spans {len(run)} lines; a comment is one "
                "line", file=relative, line=run[0]))
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return violations
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body = getattr(node, "body", [])
        if not body or not isinstance(body[0], ast.Expr):
            continue
        value = body[0].value
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            if value.end_lineno and value.end_lineno > value.lineno:
                violations.append(Violation(
                    f"{relative}:{value.lineno}: docstring spans "
                    f"{value.end_lineno - value.lineno + 1} lines; write one line and move the "
                    "rest to the module README", file=relative, line=value.lineno))
    return violations


def _other_violations(path: Path, relative: str) -> list[Violation]:
    marker = COMMENT_SYNTAX.get(path.suffix) or COMMENT_SYNTAX.get(path.name)
    if not marker:
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    numbers = [number for number, text in enumerate(lines, 1)
               if _is_comment(text, marker) and not _is_own_line(text, marker)]
    return [Violation(
        f"{relative}:{run[0]}: comment block spans {len(run)} lines; a comment is one line",
        file=relative, line=run[0]) for run in _runs(numbers) if len(run) > 1]


def check_comments(root: Path) -> list[Violation]:
    """Every comment block is a single line, in every language the repo writes."""
    violations = []
    for path in _files(root, {*COMMENT_SYNTAX}):
        relative = path.relative_to(root).as_posix()
        if path.suffix == ".py":
            violations.extend(_python_violations(path, relative))
        else:
            violations.extend(_other_violations(path, relative))
    return violations


def check_budgets(root: Path) -> list[Violation]:
    """A document over the reading budget is split, by Diataxis type or by audience."""
    violations = []
    for path in _files(root, DOCUMENT_SUFFIXES):
        if path.relative_to(root).as_posix() in BUDGET_EXEMPT:
            continue
        words = len(path.read_text(encoding="utf-8", errors="replace").split())
        if words > MAX_WORDS:
            relative = path.relative_to(root).as_posix()
            violations.append(Violation(
                f"{relative}: {words} words, over the {MAX_WORDS}-word reading budget; split it "
                "by Diataxis type or by audience", file=relative))
    return violations


def check(root: Path) -> list[Violation]:
    return check_comments(root) + check_budgets(root)


def main(argv: list[str] | None = None) -> int:
    argument = (argv or sys.argv[1:] or [Path(__file__).resolve().parent.parent])[0]
    root = Path(argument).resolve()
    problems = check(root)
    if problems:
        print("Documentation violations:\n")
        for problem in problems:
            print(f"  - {problem}")
            annotate.error(str(problem), title="Documentation",
                           file=problem.file, line=problem.line)
        print("\nSee AGENTS.md -> Documentation for the rules these check.")
        return 1
    print(f"Documentation OK: one-line comments, every checked document under {MAX_WORDS} words")
    annotate.notice("documentation rules hold")
    return 0


if __name__ == "__main__":
    sys.exit(annotate.run(main))
