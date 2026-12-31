"""Run one audit scan by name and annotate its findings (usage and policy: utils/README.md)."""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import annotate
import audit_scans


@dataclass(frozen=True)
class Scan:
    """How to run and read one scanner, and which exit codes mean it ran to completion."""

    parse: Callable[[str], list | None]
    command: tuple[str, ...]
    clean_exit: frozenset[int]
    # False when the raw output contains the secret it found; see utils/README.md.
    echo: bool = True


TOOLS = {
    "bandit": Scan(audit_scans.bandit, ("bandit",), frozenset({0, 1})),
    "npm": Scan(audit_scans.npm_audit, ("npm",), frozenset({0, 1})),
    "pip-audit": Scan(audit_scans.pip_audit, ("pip-audit",), frozenset({0, 1})),
    # 183 is truffleHog's `--fail`: it reported findings and still completed.
    "trufflehog": Scan(audit_scans.trufflehog, ("trufflehog",), frozenset({0, 183}),
                       echo=False),
}


def _print_findings(findings: list) -> None:
    """A readable line per finding, for the scanners without echoed output to read."""
    for finding in findings:
        where = finding.file or ""
        if where and finding.line:
            where = f"{where}:{finding.line}"
        print(f"  [{finding.level}] {finding.title or ''}: {finding.message}"
              + (f" ({where})" if where else ""))


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if not args or args[0] not in TOOLS:
        known = ", ".join(sorted(TOOLS))
        print(f"usage: audit_scan.py <{known}> -- [command...]", file=sys.stderr)
        return 2

    name = args.pop(0)
    if args and args[0] == "--":
        args.pop(0)
    scan = TOOLS[name]
    # The scan name already names the binary, so the caller need not repeat it.
    if scan.command and (not args or Path(args[0]).name != scan.command[0]):
        args = [*scan.command, *args]
    if not args:
        print("audit_scan.py: no command given after --", file=sys.stderr)
        return 2
    outcome = {}

    def parse(stdout: str):
        # Printed here so the readable lines land before the annotations that follow.
        findings = scan.parse(stdout)
        outcome["findings"] = findings
        if not scan.echo and findings:
            _print_findings(findings)
        return findings or []

    # A missing binary is a misconfigured workflow, not a finding, so it still fails.
    status = annotate.tool(args, title=name, parse=parse, echo=scan.echo)
    if status == 127:
        return 127
    findings = outcome.get("findings")

    # Findings are annotations, so the exit status is not the signal.
    if findings is None:
        # Unreadable output must not pass for a clean audit.
        annotate.warning(f"{name}: could not parse the report (exit {status}); "
                         "the scan may not have run", title=name)
    elif not findings and status not in scan.clean_exit:
        # An empty report from a scan that did not finish is a scan of nothing, not a clean repo.
        annotate.error(f"{name}: the scan did not complete (exit {status}); "
                       "no findings does not mean no findings", title=name)
    elif not findings:
        annotate.notice(f"{name}: no findings", title=name)
    return 0


if __name__ == "__main__":
    sys.exit(annotate.run(main))
