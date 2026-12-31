# Decisions: annotation and audit policy

Explanation. Each entry is one decision and the reason for it; a comment cites the number and stops. Index: [decisions.md](../decisions.md). The variable table is in [annotations.md](../../reference/annotations.md).

### D20 Annotations are environment-gated, not import-gated

A developer's terminal must never show `::error file=…` noise, and no other CI runner understands it. `GITHUB_ACTIONS` turns the syntax on; `ANNOTATIONS` overrides in either direction. Scripts call `annotate.error(...)` unconditionally and print a readable line beside it, so one code path serves both.

### D21 The audit wrapper always exits 0

Severity is carried by annotations. Under `continue-on-error`, a non-zero exit makes GitHub post its own untitled "Process completed with exit code N" failure, which looks identical whether a dependency is vulnerable or a scanner is broken. A scanner that cannot run still fails loudly with 127.

### D22 A secret is a warning, not an error

Under `continue-on-error` neither level fails the build, so an error would be an error that fails nothing, and people learn to ignore errors. A warning is still the loudest non-blocking level, and verified findings outrank unverified ones when the cap drops some.

### D23 "Could not read the report" is not "no findings"

A parser returns `[]` for "read it, found nothing" and `None` for "could not read it". The second annotates a warning. This distinction is why the wrong truffleHog, the v2 PyPI package, went unnoticed for months: it emitted output nothing could read, and an empty result passed for a clean scan.

### D24 Each scan names the exit codes that mean it completed

Every scanner signals findings with a non-zero exit, so `0` alone cannot mean "ran to completion". A scan that exits outside its declared set with no findings annotates an error, because truffleHog prints an empty report and exits 1 when it cannot resolve a ref, and that would otherwise be a green check on a scan of nothing.

### D25 truffleHog runs with `--no-verification`

Verification asks each provider's API whether a found credential is live, which sends candidate secrets off the runner and into a third party's logs. The annotations therefore say a finding is pattern-matched, and `Verified: true` is still handled for the day the flag changes deliberately.

### D26 truffleHog's raw JSON is not echoed

It carries the matched credential in `Raw`, `RawV2` and `SecretParts`, and a log on a public repository is public. The parser reads none of those fields, not even `Redacted`, which some detectors leave intact, and `audit_scan.py` prints its own line so a local run still shows something.

### D27 Annotation counts stay under GitHub's per-step cap by aggregating

GitHub renders at most 10 warnings and 10 errors per step and drops the rest silently. pip-audit is aggregated per package, npm reports direct dependencies only, and truffleHog caps at 9 so its own summary warning fits inside the tenth slot.

### D28 The pin list is regenerated, never hand-edited

`utils/sync_requirements.py` writes `requirements.txt` from `[project].dependencies`. Path-sourced dependencies are omitted: they are not on an index, so they have no version to audit, and naming one makes `pip-audit -r` fail before it scans anything, which behind `continue-on-error` reads as a pass. CI's `pip install --dry-run` gate is fatal for that reason.
