"""Turn the audit tools' machine-readable output into annotations.

Each adapter parses a tool's JSON on stdout and returns `annotate.Annotation`s. The tools have
no common format, and two have none worth using at all:

- bandit can emit workflow commands directly (`-f custom --msg-template`), but it has no notion
  of mapping severity onto annotation level and its template cannot emit a comma inside the
  file property, so the mapping lives here instead.
- truffleHog (the PyPI v2 tool this repo installs) emits one JSON object per *finding*, with the
  whole commit message, diff and every matched string. There is no per-line location to
  annotate, so a finding becomes one annotation naming the ref and file.
- npm audit is a report tree keyed by package, with advisories nested under `via`.

These functions are pure: stdin is a string, output is a list. That keeps every mapping
testable without running the tools, which matters because the interesting cases (a vulnerability
with no advisory URL, a finding with no path) are awkward to produce on demand.
"""

from __future__ import annotations

import json
from pathlib import Path

from annotate import Annotation

# bandit's severity is its own scale; the mapping is a policy decision, not a translation.
# LOW stays a notice rather than being dropped: "assert used" is fine in tests and noise in a
# library, and a human should be able to see it and decide.
BANDIT_LEVELS = {"HIGH": "error", "MEDIUM": "warning", "LOW": "notice"}
BANDIT_FALLBACK_LEVEL = "warning"

# npm audit severity: info/low are not actionable in a dependency tree and would bury the real
# ones, so they degrade to notices instead of warnings.
NPM_LEVELS = {"critical": "error", "high": "error", "moderate": "warning",
              "low": "notice", "info": "notice"}

# A report can run to hundreds of annotations; GitHub rejects a step beyond 10 warnings and 10
# errors, so state the total and show the most severe. The rest remain in the echoed JSON.
MAX_ANNOTATIONS = 10


def _relative(path: str) -> str:
    """Findings often carry absolute paths; annotations must be repo-relative or they vanish."""
    try:
        return Path(path).resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return path


def bandit(stdout: str) -> list[Annotation]:
    """bandit -f json -> one annotation per finding, with the file and line it flagged."""
    try:
        report = json.loads(stdout or "{}")
    except json.JSONDecodeError:
        return []

    findings = report.get("results") or []
    ranked = sorted(
        findings,
        key=lambda f: list(BANDIT_LEVELS).index(f.get("issue_severity", BANDIT_FALLBACK_LEVEL))
        if f.get("issue_severity") in BANDIT_LEVELS else len(BANDIT_LEVELS),
    )

    annotations = [
        Annotation(
            level=BANDIT_LEVELS.get(finding.get("issue_severity"), BANDIT_FALLBACK_LEVEL),
            message=f"{finding.get('issue_text', 'finding')} ({finding.get('test_name', '?')})",
            file=_relative(finding["filename"]) if finding.get("filename") else None,
            line=(finding["line_number"]
                  if isinstance(finding.get("line_number"), int) else None),
            title=f"bandit {finding.get('test_id', '')}".strip(),
        )
        for finding in ranked[:MAX_ANNOTATIONS]
    ]

    if len(findings) > MAX_ANNOTATIONS:
        annotations.append(Annotation(
            level="warning",
            message=f"{len(findings)} findings; the {MAX_ANNOTATIONS} most severe are annotated "
                    f"above, the rest are in the step log",
            title="bandit",
        ))
    return annotations


def trufflehog(stdout: str) -> list[Annotation]:
    """truffleHog --json (one object per finding, no line numbers) -> one annotation each."""
    annotations = []
    for line in (stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            finding = json.loads(line)
        except json.JSONDecodeError:
            continue

        reason = finding.get("reason") or "secret detected"
        path = finding.get("path")
        commit = (finding.get("commitHash") or "")[:12]
        parts = [reason]
        if path:
            parts.append(path)
        if commit:
            parts.append(f"commit {commit}")
        annotations.append(Annotation(
            level="error",
            message=" — ".join(parts),
            file=_relative(path) if path else None,
            title="truffleHog",
        ))
    return annotations[:MAX_ANNOTATIONS]


def npm_audit(stdout: str,
              lockfile: str = "projects/frontend/package-lock.json") -> list[Annotation]:
    """npm audit --json -> one annotation per vulnerable package, with its advisory title."""
    try:
        report = json.loads(stdout or "{}")
    except json.JSONDecodeError:
        return []

    vulnerabilities = report.get("vulnerabilities") or {}
    ordered = sorted(
        vulnerabilities.items(),
        key=lambda item: list(NPM_LEVELS).index(item[1].get("severity", "low"))
        if item[1].get("severity") in NPM_LEVELS else len(NPM_LEVELS),
    )

    annotations = []
    for name, info in ordered[:MAX_ANNOTATIONS]:
        advisories = [
            via["title"] for via in info.get("via") or []
            if isinstance(via, dict) and via.get("title")
        ]
        detail = advisories[0] if advisories else "vulnerable dependency"
        fixed = info.get("fixAvailable")
        suffix = ""
        if isinstance(fixed, dict) and fixed.get("name"):
            suffix = f"; fix by upgrading {fixed['name']} to {fixed.get('version')}"
        elif fixed is True:
            suffix = "; run npm audit fix"
        annotations.append(Annotation(
            level=NPM_LEVELS.get(info.get("severity"), "warning"),
            message=f"{name}: {detail}{suffix}",
            file=lockfile,
            title=f"npm audit ({info.get('severity', 'unknown')})",
        ))
    return annotations
