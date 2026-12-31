# Annotations reference

Reference. What each script prints, when it prints it, and which exit code means what. The reasoning is [D20–D28](../explanation/decisions/annotations.md); the parsers are in `utils/audit_scans.py`.

## When annotations are emitted

| Variable | Effect |
|---|---|
| `GITHUB_ACTIONS=true` | Set by GitHub's runner. Turns annotations on. |
| `ANNOTATIONS=on` | Opts in; still needs `GITHUB_ACTIONS`. |
| `ANNOTATIONS=off` | Opts out anywhere, including on GitHub. |
| unset | Off. A developer's terminal sees only the readable lines. |

`utils/annotate.py` holds the workflow-command syntax. Nothing else in the repo knows it. `ANNOTATIONS` also selects the local ESLint formatter (`--format=./eslint-github-formatter.mjs`) in `npm run lint`.

## Severity policy

| Tool | Mapping |
|---|---|
| bandit | `HIGH` → error, `MEDIUM` → warning, `LOW` → notice |
| npm audit | `critical`/`high` → error, `moderate` → warning, `low`/`info` → notice |
| pip-audit | one error per vulnerable package, aggregated |
| truffleHog | warning, always; verified findings first |

## Limits

GitHub renders at most 10 warnings and 10 errors per step and drops the rest without saying so ([D27](../explanation/decisions/annotations.md)).

| Tool | Cap | Why |
|---|---|---|
| bandit | 10, most severe first | A summary warning is appended only when the cap has room. |
| pip-audit | 10 packages | Advisories are aggregated per package, not listed. |
| npm audit | 10 direct packages | A transitive advisory appears once per path that reaches it. |
| truffleHog | 9 | Each finding is a warning, and the summary is the tenth. |

## Exit codes

| Script | Exit 0 means | Non-zero means |
|---|---|---|
| `check_layout.py` | Every rule holds | 1: at least one violation |
| `check_docs.py` | Every rule holds | 1: at least one violation |
| `sync_requirements.py` | `requirements.txt` rewritten | 1: an unexpected exception |
| `audit_scan.py` | The scan ran; findings are annotations | 2: bad scan name; 127: binary missing |

`audit_scan.py` exits 0 whatever the scanner found ([D21](../explanation/decisions/annotations.md)). It annotates an error when a scan produced no findings but exited outside the codes its tool declares as complete ([D24](../explanation/decisions/annotations.md)).

## Reading the results

```sh
gh api repos/<owner>/<repo>/actions/runs/<run>/jobs --jq '.jobs[0].id'   # then
gh api repos/<owner>/<repo>/check-runs/<job>/annotations
```

The step log looks the same whether annotations were emitted or not, so the API is the check. An annotation with no file appears under `.github`: GitHub anchors it to the step, which is not a bug.
