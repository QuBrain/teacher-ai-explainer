"""Tests for the documentation checker: one-line comments and the reading budget."""

import textwrap
from pathlib import Path

import check_docs


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(content))


def test_one_line_comments_pass(tmp_path):
    _write(tmp_path / "libs" / "core" / "module.py", """
        # A single line says what this is.
        import json

        def f():
            # One line here too.
            return json
    """)
    assert check_docs.check(tmp_path) == []


def test_two_line_python_comment_is_reported(tmp_path):
    _write(tmp_path / "libs" / "core" / "module.py", """
        # First line of a block.
        # Second line of the same block.
        import json
    """)
    [violation] = check_docs.check(tmp_path)
    assert violation.line == 2
    assert "one line" in str(violation)


def test_two_line_docstring_is_reported(tmp_path):
    _write(tmp_path / "libs" / "core" / "module.py", '''
        """First line.

        Second paragraph.
        """
    ''')
    assert any("docstring" in str(problem) for problem in check_docs.check(tmp_path))


def test_one_line_docstring_passes(tmp_path):
    _write(tmp_path / "libs" / "core" / "module.py", '''
        """One line is the whole docstring."""
    ''')
    assert check_docs.check(tmp_path) == []


def test_shebang_is_not_a_comment_block(tmp_path):
    _write(tmp_path / "utils" / "script.sh", "#!/usr/bin/env bash\n# Only line.\nset -e\n")
    assert check_docs.check(tmp_path) == []


def test_tool_directive_is_not_a_comment_block(tmp_path):
    _write(tmp_path / "src" / "app.tsx", """
        // The layout effect runs once.
        // eslint-disable-next-line react-hooks/exhaustive-deps
        export const x = 1;
    """)
    assert check_docs.check(tmp_path) == []


def test_justfile_is_checked(tmp_path):
    _write(tmp_path / "justfile", "# One.\n# Two.\ndefault:\n    @just --list\n")
    assert any("one line" in str(problem) for problem in check_docs.check(tmp_path))


def test_two_line_yaml_comment_is_reported(tmp_path):
    _write(tmp_path / ".github" / "workflows" / "ci.yml", """
        # First line.
        # Second line.
        name: CI
    """)
    assert any("one line" in str(problem) for problem in check_docs.check(tmp_path))


def test_two_line_typescript_comment_is_reported(tmp_path):
    _write(tmp_path / "src" / "app.ts", """
        // First line.
        // Second line.
        export const x = 1;
    """)
    assert any("one line" in str(problem) for problem in check_docs.check(tmp_path))


def test_comments_in_generated_directories_are_ignored(tmp_path):
    _write(tmp_path / "node_modules" / "pkg" / "index.js", "// one\n// two\n")
    _write(tmp_path / ".venv" / "lib" / "mod.py", "# one\n# two\n")
    assert check_docs.check(tmp_path) == []


def test_document_within_budget_passes(tmp_path):
    _write(tmp_path / "docs" / "short.md", "word " * (check_docs.MAX_WORDS - 1))
    assert check_docs.check(tmp_path) == []


def test_document_over_budget_is_reported(tmp_path):
    _write(tmp_path / "docs" / "long.md", "word " * (check_docs.MAX_WORDS + 1))
    [violation] = check_docs.check(tmp_path)
    assert violation.file == "docs/long.md"
    assert "reading budget" in str(violation)


def test_agents_md_is_exempt_from_the_budget(tmp_path):
    _write(tmp_path / "AGENTS.md", "word " * (check_docs.MAX_WORDS + 1))
    assert check_docs.check(tmp_path) == []


def test_agents_md_still_obeys_the_comment_rules(tmp_path):
    _write(tmp_path / "AGENTS.md", "# Guide\n\n```\n# one\n# two\n```\n")
    assert check_docs.check(tmp_path) == []


def test_main_points_at_the_offending_file(tmp_path, capsys):
    _write(tmp_path / "docs" / "long.md", "word " * (check_docs.MAX_WORDS + 1))
    assert check_docs.main([str(tmp_path)]) == 1
    assert "docs/long.md" in capsys.readouterr().out
