"""Tests for the annotation plugin.

The contract that matters: nothing is printed unless GitHub's runner is executing us, and when
it is, the output is exactly the workflow-command syntax GitHub parses. Anything else either
litters a developer's terminal or produces annotations GitHub silently ignores.
"""

import annotate
import pytest


@pytest.fixture
def github(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.delenv("ANNOTATIONS", raising=False)
    return monkeypatch


@pytest.fixture
def local(monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("ANNOTATIONS", raising=False)
    return monkeypatch


def test_silent_when_not_on_github(local, capsys):
    annotate.error("boom")
    annotate.warning("careful")
    annotate.notice("hello")
    assert capsys.readouterr().out == ""


def test_message_only(github, capsys):
    annotate.warning("disk nearly full")
    assert capsys.readouterr().out == "::warning::disk nearly full\n"


def test_file_and_line(github, capsys):
    annotate.error("may not import 'backend'", file="libs/core/pkg/x.py", line=3)
    assert capsys.readouterr().out == (
        "::error file=libs/core/pkg/x.py,line=3::may not import 'backend'\n"
    )


def test_all_properties(github, capsys):
    annotate.error("bad", title="Layout", file="a/b.py", line=2, end_line=4, column=7)
    assert capsys.readouterr().out == (
        "::error title=Layout,file=a/b.py,line=2,endLine=4,col=7::bad\n"
    )


def test_data_escaping_keeps_colons_and_commas(github, capsys):
    annotate.error('expected a, got b: see file=app.py,line=2', file="app.py", line=2)
    out = capsys.readouterr().out
    assert out.endswith("::expected a, got b: see file=app.py,line=2\n")
    assert out.startswith("::error file=app.py,line=2::")


def test_property_escaping_cannot_break_the_header(github, capsys):
    annotate.error("bad", file="weird,path:x.py", line=1)
    out = capsys.readouterr().out
    assert out == "::error file=weird%2Cpath%3Ax.py,line=1::bad\n"


def test_newlines_in_a_message_cannot_inject_a_second_command(github, capsys):
    annotate.error("first\n::error::forged")
    out = capsys.readouterr().out
    assert out == "::error::first%0A::error::forged\n"
    assert out.count("::error") == 2  # the forged one is escaped into the message, not a command


def test_percent_is_encoded_before_the_codes_derived_from_it(github, capsys):
    annotate.error("100% done")
    assert capsys.readouterr().out == "::error::100%25 done\n"


def test_opt_out_beats_github(github, capsys):
    github.setenv("ANNOTATIONS", "off")
    annotate.error("boom")
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("value", ["false", "0", "no", "OFF", " False "])
def test_opt_out_accepts_the_obvious_spellings(github, capsys, value):
    github.setenv("ANNOTATIONS", value)
    annotate.error("boom")
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("value", ["true", "1", "TRUE", " yes "])
def test_enablement_accepts_the_obvious_spellings(local, capsys, value):
    local.setenv("GITHUB_ACTIONS", value)
    annotate.notice("hi")
    assert capsys.readouterr().out == "::notice::hi\n"


def test_relative_paths_are_repo_scoped(tmp_path):
    root = tmp_path
    nested = root / "libs" / "core" / "pkg" / "x.py"
    nested.parent.mkdir(parents=True)
    nested.write_text("")
    assert annotate.relative(nested, root) == "libs/core/pkg/x.py"
    assert annotate.relative("libs/core/x.py", root) == "libs/core/x.py"


def test_relative_leaves_outside_paths_alone(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "elsewhere.py"
    outside.write_text("")
    assert annotate.relative(outside, root) == str(outside)


def test_run_returns_the_script_result(local):
    assert annotate.run(lambda argv: 0) == 0
    assert annotate.run(lambda argv: 1) == 1


def test_run_annotates_an_unexpected_exception(github, capsys):
    def explode(argv):
        raise ValueError("manifest is not valid TOML")

    assert annotate.run(explode) == 1
    captured = capsys.readouterr()
    assert "::error::ValueError: manifest is not valid TOML" in captured.out
    assert "ValueError: manifest is not valid TOML" in captured.err


def test_enabled_override_does_not_turn_on_a_non_github_runner(local, capsys):
    """ANNOTATIONS=on is not a promise that GitLab will read the syntax."""
    local.setenv("ANNOTATIONS", "on")
    annotate.error("boom")
    assert capsys.readouterr().out == ""


def test_enabled_override_works_on_github(github, capsys):
    github.setenv("ANNOTATIONS", "on")
    annotate.notice("hi")
    assert capsys.readouterr().out == "::notice::hi\n"
