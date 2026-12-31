"""Pure functions that turn each audit tool's JSON into annotations (policy: utils/README.md)."""

from __future__ import annotations

import json
from pathlib import Path

from annotate import Annotation

# Severity policy per tool; see docs/reference/annotations.md.
BANDIT_LEVELS = {"HIGH": "error", "MEDIUM": "warning", "LOW": "notice"}
BANDIT_FALLBACK_LEVEL = "warning"

NPM_LEVELS = {"critical": "error", "high": "error", "moderate": "warning",
              "low": "notice", "info": "notice"}

MAX_ANNOTATIONS = 10

TRUFFLEHOG_MAX_ANNOTATIONS = 9

TRUFFLEHOG_LEVEL = "warning"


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
    """pip-audit --format json -> one annotation per package, not per advisory."""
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
    """truffleHog v3 `--json` -> one annotation per finding, on its line, never the secret."""
    unverified, confirmed = [], []
    for line in (stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            finding = json.loads(line)
        except json.JSONDecodeError:
            return None
        if not isinstance(finding, dict):
            return None
        source = _source_block(finding)
        # No v3 source block means this is not output we can place; guessing is not allowed.
        if not source and "DetectorName" not in finding:
            return None

        path = source.get("file") if isinstance(source.get("file"), str) else None
        reported = source.get("line")
        reported = reported if isinstance(reported, int) else None
        file, line = _anchor(path, reported)
        commit = source.get("commit")
        commit = commit[:12] if isinstance(commit, str) else ""

        # The message keeps the reported line even where the annotation cannot: deleted files count.
        parts = [f"{_detector(finding)} secret", _verification(finding)]
        if path:
            parts.append(f"{path}:{reported}" if reported else path)
        if commit:
            parts.append(f"commit {commit}")
        guide = _rotation_guide(finding)
        message = " — ".join(parts)
        if guide:
            message += f"; rotate it: {guide}"

        annotation = Annotation(
            level=TRUFFLEHOG_LEVEL,
            message=message,
            file=file,
            line=line,
            title=f"truffleHog ({_detector(finding)})",
        )
        (confirmed if finding.get("Verified") is True else unverified).append(annotation)

    # Verified findings outrank pattern matches when the cap forces some to be dropped.
    ranked = [*confirmed, *unverified]
    if len(ranked) > TRUFFLEHOG_MAX_ANNOTATIONS:
        remaining = len(ranked) - TRUFFLEHOG_MAX_ANNOTATIONS
        ranked = ranked[:TRUFFLEHOG_MAX_ANNOTATIONS] + [Annotation(
            level="warning",
            message=f"{remaining} more finding(s), listed in full above — each one needs the "
                    f"same treatment as the annotated ones, it is only GitHub's per-step "
                    f"annotation limit that hides them",
            title="truffleHog",
        )]
    return ranked


def _source_block(finding: dict) -> dict:
    """The one source-specific block v3 nests the location in: Git, Filesystem, S3, ..."""
    metadata = finding.get("SourceMetadata")
    data = metadata.get("Data") if isinstance(metadata, dict) else None
    if not isinstance(data, dict):
        return {}
    for block in data.values():
        if isinstance(block, dict):
            return block
    return {}


def _detector(finding: dict) -> str:
    """The detector that matched, e.g. AWS or PrivateKey; the numeric id if that is all."""
    name = finding.get("DetectorName")
    if isinstance(name, str) and name:
        return name
    identifier = finding.get("DetectorType")
    return f"detector {identifier}" if isinstance(identifier, int) else "unknown"


def _verification(finding: dict) -> str:
    """Say whether anyone confirmed the credential, so the message cannot overstate it."""
    if finding.get("Verified") is True:
        return "verified live by the provider"
    error = finding.get("VerificationError")
    if isinstance(error, str) and error:
        return "unverified (verification failed)"
    return "unverified (verification is disabled, so the provider was never asked)"


def _rotation_guide(finding: dict) -> str:
    """truffleHog knows how to rotate each credential type; that is the actual next step."""
    extra = finding.get("ExtraData")
    guide = extra.get("rotation_guide") if isinstance(extra, dict) else None
    return guide if isinstance(guide, str) and guide.startswith("http") else ""


def _anchor(path: str | None, line: int | None) -> tuple[str | None, int | None]:
    """Anchor only to a line that exists in the checkout; the file may be gone or have moved."""
    if not path:
        return None, None
    resolved = Path(path) if Path(path).is_absolute() else Path.cwd() / path
    try:
        total = len(resolved.read_text(encoding="utf-8", errors="replace").splitlines())
    except OSError:
        return None, None
    if line is None or not 1 <= line <= total:
        return _relative(path), None
    return _relative(path), line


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
    # `isDirect` marks the packages someone can choose to upgrade; the rest are paths to them.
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
            # Each installed package has a `"node_modules/<name>": {` entry, so point at that.
            line=_line_of(lockfile, f'"node_modules/{name}":'),
            title=f"npm audit ({info.get('severity', 'unknown')})",
        ))
    return annotations
