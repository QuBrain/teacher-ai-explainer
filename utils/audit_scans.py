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

A parser returns `None` when it cannot read the output at all, and `[]` when it read the output
and there was nothing to report. The difference is the whole point: "no findings" and "I could
not understand this tool" must never look the same in a build log, because the second one is how
a broken step passes for a clean audit.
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

# GitHub keeps at most 10 warnings and 10 errors per step, so anything past that is silently
# dropped. Rather than truncate a list and hope, annotations are aggregated to well under the
# cap and the echo carries the detail: 42 advisories for one pinned package is one row saying
# "upgrade litellm", not 42 rows all pointing at the same line.
MAX_ANNOTATIONS = 10


def _repo_root() -> Path:
    """utils/ is one level below the repo root, wherever the caller's cwd happens to be."""
    return Path(__file__).resolve().parent.parent


def _line_of(path: str, needle: str) -> int | None:
    """Line in a manifest that pins `needle`, so the annotation lands on the row to edit."""
    resolved = Path(path) if Path(path).is_absolute() else _repo_root() / path
    try:
        for number, text in enumerate(resolved.read_text(encoding="utf-8").splitlines(), 1):
            if needle.lower() in text.lower():
                return number
    except OSError:
        return None
    return None


def _relative(path: str) -> str:
    """Findings often carry absolute paths; annotations must be repo-relative or they vanish."""
    try:
        return Path(path).resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return path


def pip_audit(stdout: str,
              requirements: str = "projects/backend/requirements.txt") -> list[Annotation] | None:
    """pip-audit --format json -> one annotation per vulnerable package.

    One per package, not per advisory: this repo pins litellm 1.63.0, which carries 41
    advisories, and 41 annotations saying "upgrade litellm" would use up GitHub's cap and tell
    nobody anything. The annotation names the package, how many advisories it has and the
    nearest fix; the full list is in the echoed JSON.
    """
    try:
        report = json.loads(stdout) if stdout.strip() else None
    except json.JSONDecodeError:
        return None
    if not isinstance(report, dict):
        return None

    annotations = []
    for dependency in report.get("dependencies") or []:
        vulns = dependency.get("vulns") or []
        if not vulns:
            continue

        name = dependency.get("name") or "unknown"
        version = dependency.get("version") or "?"
        # The lowest fix that clears the most advisories is the upgrade to suggest.
        fixes = sorted({fix for vuln in vulns for fix in (vuln.get("fix_versions") or [])},
                       key=_version_key)
        summary = f"{name} {version}: {len(vulns)} known vulnerabilit" \
                  f"{'y' if len(vulns) == 1 else 'ies'}"
        if fixes:
            summary += f"; upgrade to {fixes[0]} or later"

        annotations.append(Annotation(
            level="error",
            message=summary,
            file=requirements,
            line=_line_of(requirements, name),
            title=f"pip-audit {name}",
        ))
    return annotations[:MAX_ANNOTATIONS]


def _version_key(version: str) -> tuple:
    """Sort dotted versions numerically, so 1.83.0 sorts below 1.83.14."""
    parts = []
    for chunk in str(version).replace("-", ".").split("."):
        parts.append((0, int(chunk), "") if chunk.isdigit() else (1, 0, chunk))
    return tuple(parts)


def bandit(stdout: str) -> list[Annotation] | None:
    """bandit -f json -> one annotation per finding, with the file and line it flagged."""
    try:
        report = json.loads(stdout) if stdout.strip() else None
    except json.JSONDecodeError:
        return None
    if not isinstance(report, dict):
        return None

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


def trufflehog(stdout: str) -> list[Annotation] | None:
    """truffleHog --json (one object per finding, no line numbers) -> one annotation each.

    Empty output is a clean scan, not a failure: the tool prints nothing when it finds nothing.
    """
    annotations = []
    for line in (stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            finding = json.loads(line)
        except json.JSONDecodeError:
            return None
        # v2 always emits `reason` and `stringsFound`; anything else means the format changed
        # under us, which is a broken audit rather than a finding.
        if not isinstance(finding, dict) or "reason" not in finding:
            return None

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
              lockfile: str = "projects/frontend/package-lock.json") -> list[Annotation] | None:
    """npm audit --json -> one annotation per vulnerable package, with its advisory title."""
    try:
        report = json.loads(stdout) if stdout.strip() else None
    except json.JSONDecodeError:
        return None
    if not isinstance(report, dict):
        return None

    vulnerabilities = report.get("vulnerabilities") or {}
    # npm audit reports the dependency tree: a transitive advisory shows up once per path that
    # reaches it. `isDirect` marks the packages this project actually depends on, which are the
    # ones someone can choose to upgrade.
    direct = {name: info for name, info in vulnerabilities.items() if info.get("isDirect")}
    ordered = sorted(
        (direct or vulnerabilities).items(),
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
            # A package with no line is anchored to the top of the file, which reads as "the
            # lockfile is wrong" rather than "this entry is". Each installed package has a
            # `"node_modules/<name>": {` entry, so point at that.
            line=_line_of(lockfile, f'"node_modules/{name}":'),
            title=f"npm audit ({info.get('severity', 'unknown')})",
        ))
    return annotations
