"""Run one audit scan and annotate its findings.

    python utils/audit_scan.py bandit -- bandit -r libs projects/backend -f json
    python utils/audit_scan.py npm -- npm audit --json
    python utils/audit_scan.py trufflehog -- trufflehog --json https://github.com/o/r.git

The scan is chosen by name because the name selects the parser; everything after `--` is passed
to the tool untouched, so this wrapper never needs to know a tool's own flags. Exit status is
the tool's, so `continue-on-error` in the workflow still decides whether the job fails.
"""

from __future__ import annotations

import sys

import annotate
import audit_scans

PARSERS = {
    "bandit": audit_scans.bandit,
    "npm": audit_scans.npm_audit,
    "trufflehog": audit_scans.trufflehog,
}

# truffleHog's JSON contains the matched credential verbatim. Echoing it would publish the
# secret in a log on a public repo, so its raw output is suppressed; bandit and npm describe
# findings without reproducing anything sensitive and stay readable in the log.
ECHO = {"bandit": True, "npm": True, "trufflehog": False}


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if not args or args[0] not in PARSERS:
        known = ", ".join(sorted(PARSERS))
        print(f"usage: audit_scan.py <{known}> -- <command...>", file=sys.stderr)
        return 2

    name = args.pop(0)
    if args and args[0] == "--":
        args.pop(0)
    if not args:
        print("audit_scan.py: no command given after --", file=sys.stderr)
        return 2

    return annotate.tool(args, title=name, parse=PARSERS[name], echo=ECHO[name])


if __name__ == "__main__":
    sys.exit(annotate.run(main))
