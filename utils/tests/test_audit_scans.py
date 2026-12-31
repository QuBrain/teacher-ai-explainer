"""Tests for the audit-tool output parsers.

The parsers are the only place tool-specific knowledge lives, so each one is pinned against
the real shape of its tool's output — captured from bandit 1.9.4, trufflehog 2.2.1 and
npm audit, not invented.
"""

import json

import audit_scans
import pytest


def _bandit_report(*results, metrics=None):
    return json.dumps({"results": list(results), "metrics": metrics or {"_totals": {}}})


def _bandit_result(**overrides):
    finding = {
        "filename": str(__import__("pathlib").Path.cwd() / "libs" / "core" / "config.py"),
        "line_number": 21,
        "issue_severity": "MEDIUM",
        "issue_text": "Possible binding to all interfaces.",
        "test_id": "B104",
        "test_name": "hardcoded_bind_all_interfaces",
    }
    finding.update(overrides)
    return finding


def test_bandit_maps_severity_onto_annotation_level():
    annotations = audit_scans.bandit(_bandit_report(
        _bandit_result(issue_severity="HIGH"),
        _bandit_result(issue_severity="MEDIUM"),
        _bandit_result(issue_severity="LOW"),
    ))

    assert [a.level for a in annotations] == ["error", "warning", "notice"]


def test_bandit_carries_file_line_and_rule():
    [annotation] = audit_scans.bandit(_bandit_report(_bandit_result()))

    assert annotation.file == "libs/core/config.py"
    assert annotation.line == 21
    assert annotation.title == "bandit B104"
    assert "Possible binding" in annotation.message


def test_bandit_puts_most_severe_first():
    annotations = audit_scans.bandit(_bandit_report(
        _bandit_result(issue_severity="LOW"),
        _bandit_result(issue_severity="HIGH"),
    ))

    assert [a.level for a in annotations] == ["error", "notice"]


def test_bandit_caps_annotations_and_states_the_total():
    findings = [_bandit_result() for _ in range(25)]
    annotations = audit_scans.bandit(_bandit_report(*findings))

    assert len(annotations) == audit_scans.MAX_ANNOTATIONS + 1
    assert "25 findings" in annotations[-1].message


def test_bandit_tolerates_a_missing_line_number():
    """Some bandit rules (e.g. B105 on a module docstring) report line 0 or omit it."""
    [annotation] = audit_scans.bandit(_bandit_report(_bandit_result(line_number=None)))
    assert annotation.line is None


def test_bandit_accepts_absolute_paths_outside_the_repo():
    [annotation] = audit_scans.bandit(
        _bandit_report(_bandit_result(filename="/elsewhere/x.py")))
    assert annotation.file == "/elsewhere/x.py"


def test_bandit_ignores_non_json():
    assert audit_scans.bandit("Traceback (most recent call last):") == []


def test_bandit_handles_an_empty_report():
    assert audit_scans.bandit(_bandit_report()) == []


def _trufflehog_finding(**overrides):
    finding = {
        "branch": "origin/main",
        "commitHash": "d99e82dc763e0aaaa489930dfa3a2f20585cd0ec",
        "path": "libs/teacher_ai_core/uv.lock",
        "reason": "High Entropy",
        "stringsFound": ["6f443c9a4a8358a93a6792e2acffb9d9d5cb0a5cfd8802644b7b1c9a02e4"],
    }
    finding.update(overrides)
    return json.dumps(finding)


def test_trufflehog_parses_one_json_object_per_line():
    stdout = "\n".join([
        _trufflehog_finding(path="a.py"),
        _trufflehog_finding(path="b.py", commitHash="abc1234567890"),
    ])

    annotations = audit_scans.trufflehog(stdout)

    assert len(annotations) == 2
    assert [a.level for a in annotations] == ["error", "error"]
    assert annotations[0].file == "a.py"


def test_trufflehog_names_the_ref_so_a_finding_is_locatable():
    [annotation] = audit_scans.trufflehog(_trufflehog_finding())

    assert "commit d99e82dc763e" in annotation.message
    assert "libs/teacher_ai_core/uv.lock" in annotation.message


def test_trufflehog_never_leaks_the_matched_string():
    """The step log is public on a public repo; the secret itself must not be echoed."""
    [annotation] = audit_scans.trufflehog(_trufflehog_finding())

    assert "6f443c9a4a8358a93a6792e2acffb9d9d5cb0a5cfd8802644b7b1c9a02e4" not in annotation.message


def test_trufflehog_skips_unparseable_lines():
    stdout = _trufflehog_finding() + "\nnot json\n"
    assert len(audit_scans.trufflehog(stdout)) == 1


def _npm_report(*entries):
    return json.dumps({"vulnerabilities": dict(entries)})


def test_npm_maps_severity_and_names_the_advisory():
    annotations = audit_scans.npm_audit(_npm_report(
        ("@babel/core", {
            "severity": "low",
            "via": [{"title": "@babel/core: Arbitrary File Read"}],
            "fixAvailable": True,
        }),
        ("brace-expansion", {
            "severity": "high",
            "via": [{"title": "brace-expansion: DoS"}],
            "fixAvailable": True,
        }),
    ))

    assert [a.level for a in annotations] == ["error", "notice"]
    assert "@babel/core: Arbitrary File Read" in annotations[1].message


def test_npm_includes_the_fix_target_when_upgrading_a_parent():
    [annotation] = audit_scans.npm_audit(_npm_report(
        ("@typescript-eslint/eslint-plugin", {
            "severity": "moderate",
            "via": [{"title": "type-utils: issue"}],
            "fixAvailable": {"name": "typescript-eslint", "version": "8.99.0"},
        }),
    ))

    assert "upgrading typescript-eslint to 8.99.0" in annotation.message


def test_npm_points_at_the_lockfile_it_was_given():
    [annotation] = audit_scans.npm_audit(
        _npm_report(("x", {"severity": "high", "via": [], "fixAvailable": False})),
        lockfile="projects/frontend/package-lock.json",
    )
    assert annotation.file == "projects/frontend/package-lock.json"


def test_npm_handles_a_clean_tree():
    assert audit_scans.npm_audit(json.dumps({"vulnerabilities": {}})) == []


@pytest.mark.parametrize("severity, level", [
    ("critical", "error"),
    ("high", "error"),
    ("moderate", "warning"),
    ("low", "notice"),
])
def test_npm_severity_policy(severity, level):
    annotations = audit_scans.npm_audit(
        _npm_report(("pkg", {"severity": severity, "via": [], "fixAvailable": False})))
    assert annotations[0].level == level


def test_tool_can_suppress_raw_output(capsys, monkeypatch):
    """truffleHog's JSON contains the matched credential; echoing it would publish the secret."""
    import annotate

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    rc = annotate.tool(
        ["printf", '%s\n', '{"path":"x","reason":"AWS Key","stringsFound":["SECRET"]}'],
        title="trufflehog",
        parse=audit_scans.trufflehog,
        echo=False,
    )

    captured = capsys.readouterr()
    assert rc == 0
    assert "SECRET" not in captured.out
    assert "AWS Key" in captured.out


def test_tool_echoes_by_default(capsys, monkeypatch):
    import annotate

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    annotate.tool(["echo", "raw finding text"], title="t", parse=lambda _: [])

    assert "raw finding text" in capsys.readouterr().out


def test_tool_reports_a_missing_command(capsys, monkeypatch):
    import annotate

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    rc = annotate.tool(["definitely-not-a-real-command-xyz"], title="bandit",
                       parse=lambda _: [])

    assert rc == 127
    assert "command not found" in capsys.readouterr().out


def test_tool_returns_the_tool_exit_code(monkeypatch):
    import annotate

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert annotate.tool(["false"], title="t", parse=lambda _: []) == 1
    assert annotate.tool(["true"], title="t", parse=lambda _: []) == 0
