"""Run one audit scan and annotate its findings.

    python utils/audit_scan.py bandit -- bandit -r libs projects/backend -f json
    python utils/audit_scan.py npm -- npm audit --json
    python utils/audit_scan.py trufflehog -- trufflehog --json https://github.com/o/r.git

The scan is chosen by name because the name selects the parser; everything after `--` is passed
to the tool untouched, so this wrapper never needs to know a tool's own flags.

This always exits 0. Severity is expressed entirely through annotations, so the step's exit
status would add nothing but noise: a non-zero exit under `continue-on-error` makes GitHub post
its own untitled "Process completed with exit code N" failure annotation, which buries the
real findings in a red ✗ that means "a scanner found something" and looks identical to "the
scanner is broken". A scanner that could not run is called out by a warning annotation instead.
"""

from __future__ import annotations

import sys
from pathlib import Path

import annotate
import audit_scans

# Each entry supplies the parser and, when the tool is implied rather than spelled out, the
# command prefix. `audit_scan.py pip-audit -- -r requirements.txt` is the same as
# `audit_scan.py pip-audit -- pip-audit -r requirements.txt`, so the workflow does not have to
# repeat a binary name the scan name already determines.
TOOLS = {
    "bandit": (audit_scans.bandit, ("bandit",), True),
    "npm": (audit_scans.npm_audit, ("npm",), True),
    "pip-audit": (audit_scans.pip_audit, ("pip-audit",), True),
    "trufflehog": (audit_scans.trufflehog, ("trufflehog",), False),
}



def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if not args or args[0] not in TOOLS:
        known = ", ".join(sorted(TOOLS))
        print(f"usage: audit_scan.py <{known}> -- [command...]", file=sys.stderr)
        return 2

    name = args.pop(0)
    if args and args[0] == "--":
        args.pop(0)
    parser, default_command, echo = TOOLS[name]
    # `-- -r requirements.txt` and `-- pip-audit -r requirements.txt` must mean the same thing:
    # the scan name already determines the binary, so the caller need not repeat it.
    if default_command and (not args or Path(args[0]).name != default_command[0]):
        args = [*default_command, *args]
    if not args:
        print("audit_scan.py: no command given after --", file=sys.stderr)
        return 2
    outcome = {}

    def parse(stdout: str):
        outcome["findings"] = parser(stdout)
        return outcome["findings"] or []

    # A missing binary is surfaced by annotate.tool as an error annotation plus exit 127;
    # that is a misconfigured workflow, not a scan result, so it still fails the invocation.
    status = annotate.tool(args, title=name, parse=parse, echo=echo)
    if status == 127:
        return 127
    findings = outcome.get("findings")

    # See the module docstring: findings are annotations, so the exit status is not the signal.
    if findings is None:
        # The tool ran but its output could not be read. That is a broken audit, and it must
        # not pass for a clean one — this is exactly how the wrong trufflehog went unnoticed.
        annotate.warning(f"{name}: could not parse the report (exit {status}); "
                         "the scan may not have run", title=name)
    elif not findings:
        annotate.notice(f"{name}: no findings", title=name)
    return 0


if __name__ == "__main__":
    sys.exit(annotate.run(main))
