"""Tests for the audit parsers, pinned against captured bandit, truffleHog and npm output."""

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


def test_bandit_reports_unreadable_output_as_none():
    assert audit_scans.bandit("Traceback (most recent call last):") is None


def test_bandit_handles_an_empty_report():
    assert audit_scans.bandit(_bandit_report()) == []


def _trufflehog_finding(file="libs/core/leak.py", line=3,
                        commit="d99e82dc763e0aaaa489930dfa3a2f20585cd0ec", **overrides):
    """One finding as truffleHog v3.101.0 prints it; the secret is AWS's documented example key."""
    finding = {
        "SourceMetadata": {"Data": {"Git": {
            "commit": commit,
            "file": file,
            "email": "t <a@b>",
            "repository": "file:///home/runner/work/teacher-ai-explainer",
            "timestamp": "2026-12-31 07:40:46 +0000",
            "line": line,
        }}},
        "SourceID": 1,
        "SourceType": 16,
        "SourceName": "trufflehog - git",
        "DetectorType": 2,
        "DetectorName": "AWS",
        "DecoderName": "PLAIN",
        "Verified": False,
        "Raw": "AKIAIOSFODNN7EXAMPLE",
        "RawV2": "AKIAIOSFODNN7EXAMPLE:wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
        "Redacted": "AKIAIOSFODNN7EXAMPLE",
        "ExtraData": {"resource_type": "Access key"},
        "StructuredData": None,
        "SecretParts": {"access_key_id": "AKIAIOSFODNN7EXAMPLE"},
    }
    finding.update(overrides)
    return json.dumps(finding)


def test_trufflehog_parses_one_json_object_per_line():
    stdout = "\n".join([
        _trufflehog_finding(file="a.py"),
        _trufflehog_finding(file="b.py", commit="abc1234567890"),
    ])

    annotations = audit_scans.trufflehog(stdout)

    assert len(annotations) == 2
    assert [a.level for a in annotations] == ["warning", "warning"]


def test_trufflehog_annotates_the_line_the_secret_is_on(tmp_path, monkeypatch):
    """v3 carries a line number; an annotation without one lands on unrelated code."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "leak.py").write_text("one\ntwo\nAWS_KEY = 'x'\nfour\n")

    [annotation] = audit_scans.trufflehog(_trufflehog_finding(file="leak.py", line=3))

    assert annotation.file == "leak.py"
    assert annotation.line == 3


def test_trufflehog_names_the_commit_so_a_deleted_secret_is_locatable(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "leak.py").write_text("one\ntwo\nkey\nfour\n")
    [annotation] = audit_scans.trufflehog(_trufflehog_finding(file="leak.py", line=3))

    assert "commit d99e82dc763e" in annotation.message
    assert "leak.py:3" in annotation.message


def test_trufflehog_never_leaks_the_matched_string():
    """The step log is public on a public repo; the secret itself must not be echoed."""
    finding = _trufflehog_finding()
    [annotation] = audit_scans.trufflehog(finding)

    rendered = f"{annotation.title} {annotation.message}"
    for secret in ("AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI", "EXAMPLEKEY"):
        assert secret not in rendered


def test_trufflehog_says_the_credential_was_never_verified():
    """Verification is off so nothing leaves the runner; the message must not imply a live key."""
    [annotation] = audit_scans.trufflehog(_trufflehog_finding())

    assert "unverified" in annotation.message
    assert "provider was never asked" in annotation.message


def test_trufflehog_distinguishes_a_verified_finding():
    [annotation] = audit_scans.trufflehog(_trufflehog_finding(Verified=True))

    assert "verified live" in annotation.message


def test_trufflehog_points_at_how_to_rotate_the_credential():
    finding = _trufflehog_finding(ExtraData={
        "rotation_guide": "https://howtorotate.com/docs/tutorials/aws/"})
    [annotation] = audit_scans.trufflehog(finding)

    assert "https://howtorotate.com/docs/tutorials/aws/" in annotation.message


def test_trufflehog_anchors_a_history_finding_to_the_commit_not_a_stale_line(tmp_path,
                                                                        monkeypatch):
    """The file may have shrunk or gone since; an annotation past EOF is dropped by GitHub."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "leak.py").write_text("shorter\n")

    [annotation] = audit_scans.trufflehog(_trufflehog_finding(file="leak.py", line=900))

    assert annotation.file == "leak.py"
    assert annotation.line is None
    assert "commit d99e82dc763e" in annotation.message
    assert "leak.py" in annotation.message


def test_trufflehog_survives_a_deleted_file(tmp_path, monkeypatch):
    """A secret can be gone from disk and live in history, which is the case worth reporting."""
    monkeypatch.chdir(tmp_path)

    [annotation] = audit_scans.trufflehog(_trufflehog_finding(file="gone.py", line=1))

    assert annotation.file is None
    assert annotation.line is None
    assert "gone.py:1" in annotation.message


def test_trufflehog_reads_a_filesystem_source_too(tmp_path, monkeypatch):
    """The Git block is not the only shape: `filesystem` nests the same keys under Filesystem."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "x.py").write_text("one\ntwo\nthree\n")
    finding = json.loads(_trufflehog_finding())
    finding["SourceMetadata"] = {"Data": {"Filesystem": {"file": "x.py", "line": 2}}}

    [annotation] = audit_scans.trufflehog(json.dumps(finding))

    assert annotation.file == "x.py"
    assert annotation.line == 2
    assert "commit" not in annotation.message


def test_trufflehog_caps_annotations_and_states_the_remainder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "leak.py").write_text("\n" * 40)
    findings = [_trufflehog_finding(file="leak.py", line=line) for line in range(1, 26)]

    annotations = audit_scans.trufflehog("\n".join(findings))

    # One summary warning plus N findings must fit GitHub's 10-warnings-per-step limit.
    assert len(annotations) == audit_scans.TRUFFLEHOG_MAX_ANNOTATIONS + 1
    assert "16 more finding(s)" in annotations[-1].message
    # The step log has every finding; the cap is GitHub's, not the parser's.
    assert "listed in full above" in annotations[-1].message


def test_trufflehog_keeps_verified_findings_when_it_has_to_drop_some(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "leak.py").write_text("\n" * 40)
    findings = [_trufflehog_finding(file="leak.py", line=line) for line in range(1, 12)]
    findings.append(_trufflehog_finding(file="leak.py", line=12, Verified=True))

    annotations = audit_scans.trufflehog("\n".join(findings))

    assert "verified live" in annotations[0].message


def test_trufflehog_treats_a_broken_line_as_a_broken_report():
    """Better to say the audit is unreadable than to report only the parses that worked."""
    stdout = _trufflehog_finding() + "\nnot json\n"
    assert audit_scans.trufflehog(stdout) is None


def test_trufflehog_rejects_v2_output():
    """v2's shape has no location, which is how the wrong binary went unnoticed for months."""
    v2 = json.dumps({"path": "x.py", "reason": "High Entropy", "stringsFound": ["abc"]})
    assert audit_scans.trufflehog(v2) is None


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
        ["printf", '%s\n', _trufflehog_finding()],
        title="trufflehog",
        parse=audit_scans.trufflehog,
        echo=False,
    )

    captured = capsys.readouterr()
    assert rc == 0
    assert "AKIAIOSFODNN7EXAMPLE" not in captured.out
    assert "::warning title=truffleHog (AWS)" in captured.out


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


def test_tool_terminates_echoed_output_with_a_newline(capsys, monkeypatch):
    """bandit's JSON has no trailing newline; an annotation glued to '}' is not a command."""
    import annotate

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    annotate.tool(["printf", '{"results":[]}'], title="bandit",
                  parse=audit_scans.bandit)

    out = capsys.readouterr().out
    assert out == '{"results":[]}\n'


def test_parsers_distinguish_unreadable_from_clean():
    """'nothing found' and 'I could not understand the tool' must not look the same."""
    assert audit_scans.bandit('{"results": []}') == []
    assert audit_scans.bandit("Traceback (most recent call last):") is None
    assert audit_scans.bandit("") is None

    assert audit_scans.npm_audit('{"vulnerabilities": {}}') == []
    assert audit_scans.npm_audit("<html>not json</html>") is None

    assert audit_scans.trufflehog("") == []
    assert audit_scans.trufflehog('{"unexpected": "shape"}') is None


def test_npm_annotates_direct_dependencies_only():
    """A transitive advisory appears once per path to it; only direct ones are actionable."""
    report = json.dumps({"vulnerabilities": {
        "vite": {"severity": "high", "via": [], "isDirect": True},
        "postcss": {"severity": "moderate", "via": [], "isDirect": False},
    }})

    annotations = audit_scans.npm_audit(report)

    assert [a.message.split(":")[0] for a in annotations] == ["vite"]


def test_npm_falls_back_to_the_whole_tree_when_nothing_is_direct():
    report = json.dumps({"vulnerabilities": {
        "pkg": {"severity": "low", "via": [], "isDirect": False},
    }})

    assert len(audit_scans.npm_audit(report)) == 1


def _pip_report(*dependencies):
    return json.dumps({"dependencies": list(dependencies)})


def test_pip_audit_aggregates_advisories_per_package():
    """41 advisories on one pin is one row saying 'upgrade it', not 41 rows on one line."""
    report = _pip_report({"name": "litellm", "version": "1.63.0", "vulns": [
        {"id": "A", "fix_versions": ["1.83.0"]},
        {"id": "B", "fix_versions": ["1.84.0"]},
    ]})

    [annotation] = audit_scans.pip_audit(report)

    assert annotation.level == "error"
    assert "litellm 1.63.0" in annotation.message
    assert "2 known vulnerabilities" in annotation.message
    assert "1.83.0" in annotation.message


def test_pip_audit_suggests_the_lowest_fix_that_clears_the_most():
    report = _pip_report({"name": "pkg", "version": "1.0.0", "vulns": [
        {"id": "A", "fix_versions": ["1.10.0"]},
        {"id": "B", "fix_versions": ["1.9.0"]},
    ]})

    [annotation] = audit_scans.pip_audit(report)

    assert "1.9.0" in annotation.message, "1.9.0 is lower than 1.10.0 numerically"


def test_pip_audit_points_at_the_pin_in_the_requirements_file():
    report = _pip_report({"name": "litellm", "version": "1.63.0", "vulns": [{"id": "A"}]})

    [annotation] = audit_scans.pip_audit(report, requirements="projects/backend/requirements.txt")

    assert annotation.file == "projects/backend/requirements.txt"
    assert annotation.line == 3


def test_pip_audit_skips_clean_packages():
    assert audit_scans.pip_audit(_pip_report(
        {"name": "fastapi", "version": "0.128.0", "vulns": []})) == []


def test_pip_audit_reports_unreadable_output():
    assert audit_scans.pip_audit("Command 'pip-audit' not found") is None


def test_npm_points_at_the_lockfile_entry_for_the_package():
    """Line 0 reads as 'the lockfile is wrong'; the entry reads as 'this dependency is'."""
    lockfile = "projects/frontend/package-lock.json"
    report = json.dumps({"vulnerabilities": {
        "vite": {"severity": "critical", "via": [], "isDirect": True},
    }})

    [annotation] = audit_scans.npm_audit(report, lockfile=lockfile)

    assert annotation.line is not None
    lines = __import__("pathlib").Path(
        __import__("pathlib").Path(__file__).resolve().parent.parent.parent / lockfile
    ).read_text().splitlines()
    assert '"node_modules/vite"' in lines[annotation.line - 1]


def _stub_scan(monkeypatch, *, stdout="", exit_code=0, clean_exit=(0, 183), echo=False):
    """Register a scan whose tool is a shell one-liner, so the runner needs no real binary."""
    import audit_scan

    script = f"import sys; sys.stdout.write({stdout!r}); sys.exit({exit_code})"
    monkeypatch.setitem(
        audit_scan.TOOLS, "stub",
        audit_scan.Scan(audit_scans.trufflehog, ("python3",), frozenset(clean_exit),
                        echo=echo))
    return ["stub", "--", "python3", "-c", script]


def _run(monkeypatch, capsys, argv, *, github="true"):
    import audit_scan

    monkeypatch.setenv("GITHUB_ACTIONS", github)
    rc = audit_scan.main(argv)
    return rc, capsys.readouterr().out


def test_a_scan_that_did_not_complete_is_not_a_clean_scan(monkeypatch, capsys):
    """An empty report from a scan that exited 1 is a scan of nothing, not a clean repo."""
    argv = _stub_scan(monkeypatch, stdout="", exit_code=1)

    rc, out = _run(monkeypatch, capsys, argv)

    assert rc == 0
    assert "did not complete" in out
    assert "no findings does not mean no findings" in out


def test_a_completed_scan_with_no_findings_is_a_pass(monkeypatch, capsys):
    argv = _stub_scan(monkeypatch, stdout="", exit_code=0)

    rc, out = _run(monkeypatch, capsys, argv)

    assert rc == 0
    assert "no findings" in out


def test_trufflehog_exit_183_counts_as_a_completed_scan(monkeypatch, capsys, tmp_path):
    """`--fail` exits 183 once it has reported a finding; the scan itself finished."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "leak.py").write_text("one\ntwo\nkey\n")
    argv = _stub_scan(monkeypatch, stdout=_trufflehog_finding(file="leak.py", line=3) + "\n",
                      exit_code=183)

    rc, out = _run(monkeypatch, capsys, argv)

    assert rc == 0
    assert "did not complete" not in out
    assert "leak.py" in out


def test_suppressed_output_still_prints_readable_findings(monkeypatch, capsys, tmp_path):
    """echo=False hides the credential, so the readable line is what a local run sees."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "leak.py").write_text("one\ntwo\nkey\n")
    argv = _stub_scan(monkeypatch, stdout=_trufflehog_finding(file="leak.py", line=3) + "\n")

    rc, out = _run(monkeypatch, capsys, argv, github="false")

    assert rc == 0
    assert "AKIAIOSFODNN7EXAMPLE" not in out
    assert "truffleHog (AWS)" in out
    assert "leak.py:3" in out
