# Teacher AI Explainer — Agent Guide

## Working with the author

### Ask before editing

When asked a question, do not make edits until you have reached consensus with human approval. If a proposal to improve a system appears, confirm understanding before undertaking work.

The proposal names each file and what changes in it. A proposal costs the author nothing; an edit to a file they have open costs them their place.

### Say the thing

Name the file, the line, or the button. Do not describe the problem in the abstract: "nothing checks the note" beats "a sentence asserting a pairing that nothing checks".

### Answer the question asked

A question about how work is done gets an answer about how work is done. Do not review the author's work unless asked.

### Ask one question at a time, preferring actions at the end of text

Establish the context first, then ask for one decision, at a time, or all actions; on the last line! Do not ask two questions in one message, and do not bury actions, decisions, or important information in a paragraph!

### Done means checked

Before saying a change is complete, run the check that would catch the mistake you are most likely to have made. For a eval-sweep over comments, that is comparing the code with comments removed before and after.

## Documentation

How to write in this repository, in code comments and in documentation. Read it before editing any file.

### Comments are one line

Every comment block is a single line. There is no exception, in any language, including tests and CI workflows. Generated files are exempt: a tool owns them.

A comment says what the code is, or names the decision it implements (`D2`), and stops. Rationale, alternatives and mechanism go in the module's README, which the comment may cite by name.

Older modules predate this rule: do not copy their style, and do not rewrite them unless asked.

### No artificial line breaks

Do not hard-wrap prose. A paragraph is one line and a bullet is one line; the editor wraps it for whatever width the reader has. A comment sentence that needs a second line is one to shorten, not to wrap. A `description` string or docstring is prose: same rule.

Why: a wrapped paragraph reflows when a word changes, so a one-word fix arrives as six changed lines with the real edit hidden among them.

Break a line only where the break carries meaning: list items, table rows, headings, fenced code.

### Documentation follows Diataxis

Every document is one of the four [Diataxis](https://diataxis.fr) types, and its shape shows which:

| Type | Answers |
|---|---|---|
| Reference | What is the interface? |
| How-to | How do I do this one thing? |
| Explanation | Why is it shaped this way? |
| Tutorial | Teach me from nothing |

Do not mix two types in one document. Link instead.

### Say it once

A fact has one home, and everywhere else links to it. Two documents explaining the same decision drift apart, and the reader cannot tell which one is current. When you find a fact stated twice, delete the copy and link the original.

### Reading time is a budget

Ideal is under 3 minutes, and the maximum is 10. At roughly 200 words a minute that is about 600 words, and 2,000 at the limit. Check before you commit: `wc -w <file>`, divided by 200.

A document over the limit is split, by audience or by type, or cut. Length is not thoroughness: if a fact would not change what the reader does next, it does not go in.

### Plain language is encouraged

Aim for the principles of ISO 24495-1: the reader finds what they need, understands it first time, and can use it. Write for a competent engineer new to this system, and for the non-technical reader wherever one arrives. This is encouragement, not a gate: raise it in review, never block a change on phrasing alone.

- Lead with what the reader has to do or know.
- Short sentences. Active voice. Present tense. Address the reader as "you".
- Expand each acronym and abbreviation on first use in each document.
- Name a thing the same way every time; synonyms read as different things.
- Prefer the ordinary word where both are exact.
- Cut filler: "it is worth noting", "simply", "of course", "essentially".
- Absolute ISO 8601 dates — `2026-09-22`, never "last week".
- Every claim is checkable, or is marked as unverified.

### Where things go

| What you are writing | Where it goes |
|---|---|
| A comment | One line, in the code |
| A decision's reasoning | [docs/explanation/decisions.md](docs/explanation/decisions.md), one number per decision |
| How this module works | A `README.md` beside the module |
| A task the reader performs | `docs/how-to/` |
| An interface, table or list | `docs/reference/`, generated where possible |
| Why the system is shaped this way | `docs/explanation/` |
| Teaching from nothing | `docs/tutorials/` |

The reference pages marked *generated* are written by `npm run docs:generate` from the source they describe, and a test fails if they are stale. Never edit them by hand.

### These rules are checked

`scripts/documentation.test.ts` fails a multi-line comment and a document over 2,000 words. The screenshots in `docs/assets/screenshots` come from `npm run docs:screenshots`.

## Project structure

Three shelves. A **unit** is a directory that owns a manifest and a committed lock file; every
unit is buildable, lintable, and testable on its own. `just check` (also run by `just test` and
by the `Layout` CI job) enforces all of this.

| Shelf | Unit | What belongs here |
|-------|------|-------------------|
| `libs/` | `teacher_ai_core` | Reusable Python with no server or LLM dependency: `resolve_bind`, `SessionManager`, `Settings`. |
| `projects/` | `backend` | The deployable backend: standalone FastAPI/WebSocket/LiteLLM server, legacy Vertex AI server, prompt, WS/normalization tests. |
| `projects/` | `frontend` | The deployable UI: React 19 + Vite + ReactFlow + d3-force. |
| `utils/` | (the shelf itself) | Repo maintenance only: `check_layout.py`, `sync_requirements.py`, `annotate.py`. Not a package, not imported by any unit. |

The rules, and why each one earns its place:

- **`libs/` may not depend on `projects/`.** This is the whole dependency graph in one sentence:
  libs are the bottom. `check_layout.py` parses imports and fails the build on a violation, so the
  graph cannot quietly invert.
- **One language per unit.** A directory holding both `pyproject.toml` and `package.json` would
  force CI to guess which toolchain owns it. Split it into two units instead.
- **One unit exactly one level below its shelf**, with `pyproject.toml` (Python, plus `uv.lock`)
  or `package.json` (Node, plus `package-lock.json`). That fixed depth is what lets CI, `just`,
  and `check_layout.py` enumerate units without a registry.
- **Nothing lives at the repo root except the shelves and a short allow-list** (`.github`,
  `.devcontainer`, `justfile`, `ruff.toml`, `README.md`, `AGENTS.md`, `openspec`, dotfiles).
  `FORBIDDEN_ROOT_FILES` in `check_layout.py` names the files that used to sit at the root and
  must not come back.
- **`utils/` is the escape hatch for repo glue** — code that is neither a package nor a library
  relating to the product. If it only exists to keep the monorepo honest, it goes there.

Two dependency mechanisms are deliberately *not* used as the load-bearing structure:

- No **uv workspace**. A workspace would force every Python unit to share one lock file and one
  resolution, which defeats "isolate Python units". Each unit is its own uv project; the backend
  consumes the lib by path (`[tool.uv.sources]`), so `cd projects/backend && uv sync` is
  self-contained.
- No **npm workspace**. The frontend is the only Node unit today; a workspace would add a root
  `package.json` — exactly the stale-root-manifest problem this structure removed.

Cross-stack orchestration lives in the `justfile` (a recipe per unit) and in CI (a job per unit).
Neither is a package manager, so neither can be the sole thing holding the repo together.

### Adding a unit

1. Create `libs/<name>/` or `projects/<name>/` with one manifest and its lock file.
2. Depend downward only: a project may use a lib, never the reverse.
3. Add a `just` recipe if it needs a non-default command, and a CI job if it is deployable.
4. Run `just check` before pushing.

## Commands

Each unit is its own uv project / npm project, so commands run from the unit directory. The
`justfile` is the cross-stack driver; use it unless you are debugging one unit.

### Frontend (`projects/frontend/`)
```sh
npm run dev      # Vite dev server (localhost:5173)
npm run build    # Vite build → dist/
npm run lint     # ESLint v9 (flat config)
npm run typecheck # tsc --noEmit, both tsconfig projects
npm run test     # vitest
npm run preview  # Vite preview
```

### Backend (`projects/backend/`) — its own uv project
```sh
uv sync --locked                       # install from projects/backend/uv.lock into its .venv
uv run --locked python teacher_ai.py   # standalone mode (default, LiteLLM + WebSocket)
uv run --locked python teacher_ai.py --mode mcp # MCP mode (not yet implemented)
uv run --locked uvicorn main:app --reload       # legacy dev server (Vertex AI)
uv run --locked pytest -v              # backend tests
```

The backend depends on `libs/teacher_ai_core` **by path** (`[tool.uv.sources]`), so
`uv sync` here builds the lib from source — there is no publish step and no shared workspace
lock file. `requirements.txt` in this directory mirrors only the explicit top-level pins from
`[project].dependencies` (not a transitive export) and is regenerated by
`utils/sync_requirements.py` — never edit it by hand; run `just lock` instead. Path-sourced
dependencies are left out: they are not on an index, so they have no version to audit, and
naming one makes `pip-audit -r` fail before it scans anything. Keep that property — CI's
`pip install --dry-run` gate enforces it.

### Shared library (`libs/teacher_ai_core/`) — its own uv project
```sh
uv sync --locked   # pytest + ruff only; the lib has no runtime dependencies
uv run --locked pytest -v
```

### Repo tooling (`utils/`) — virtual uv project
```sh
uv run --locked python check_layout.py ..   # structure rules
uv run --locked python sync_requirements.py # refresh projects/backend/requirements.txt
uv run --locked pytest -v                   # tests for the checks themselves
```

### Annotations — GitHub-shaped output, without the repo depending on GitHub

`utils/annotate.py` translates a script's failures into `::error` / `::warning` / `::notice`
workflow commands, which GitHub's runner renders as inline annotations with the file and line
that has to change. Nothing else understands that syntax, so the plugin is the only place it
exists and it stays silent unless the environment asks for it:

| Variable | Effect |
|----------|--------|
| `GITHUB_ACTIONS=true` | Set by GitHub's runner. Turns annotations on. |
| `ANNOTATIONS=off` | Turns them off anywhere, including on GitHub. |
| `ANNOTATIONS=on` | Explicit opt-in; still requires `GITHUB_ACTIONS`. |

Scripts call `annotate.error(...)` unconditionally and print a human-readable line next to it,
so a local run stays readable and a CI run gets both. `annotate.run(main)` turns an unexpected
exception (a malformed `pyproject.toml`, say) into an annotation instead of a bare traceback.
The same idea drives the tools that support it natively, selected by `ci.yml`'s workflow-level
`env` so local invocations keep their normal format:

- `RUFF_OUTPUT_FORMAT=--output-format=github` — ruff emits one `::error` per finding (empty
  locally, so `ruff check` keeps its human format).
- `ANNOTATIONS` selects `--format=./eslint-github-formatter.mjs` in `npm run lint`, a small
  local ESLint formatter; ESLint v9 ships no GitHub formatter of its own.

`audit.yml` keeps `continue-on-error` on every scan so a vulnerable dependency never blocks a
PR. To stop that masking a broken audit, findings are annotated and a scan that could not run
never reads as a clean one:

- `utils/audit_scan.py <scan> -- [command...]` runs a scanner and turns findings into
  annotations. The scan name (`bandit`, `npm`, `pip-audit`, `trufflehog`) selects the binary
  and the parser, so the command after `--` is just the tool's own flags. Parsers live in
  `utils/audit_scans.py` as pure functions, so the severity policy is testable:
  bandit `HIGH→error, MEDIUM→warning, LOW→notice`; npm `critical/high→error,
  moderate→warning, low/info→notice`; pip-audit advisories are aggregated per package
  (`litellm 1.63.0: 32 known vulnerabilities; upgrade to 1.82.0 or later`) and point at the
  line of `requirements.txt` holding the pin; truffleHog findings point at the line the
  secret is on, name the commit, and say whether the credential was ever verified.
- **A secret is a `warning`, not an `error`.** Under `continue-on-error` neither level fails
  the build, so an error would only be an error that never fails anything. It is still the
  loudest non-blocking level, and verified findings sort ahead of unverified ones when the cap
  forces some to be dropped. truffleHog's cap is 9 rather than 10 for that reason: its summary
  warning is a tenth warning, and GitHub drops everything past the tenth silently.
- **The step always exits 0.** Severity is carried by the annotations, so an exit status would
  be a second, contradictory signal: under `continue-on-error` any non-zero exit makes GitHub
  post its own untitled "Process completed with exit code N" failure, which looks identical
  whether a dependency is vulnerable or the scanner is broken. A scanner that cannot be
  executed still fails loudly (127) with an error annotation.
- A parser returns `[]` for "read it, found nothing" and `None` for "could not read it". That
  distinction is why an unreadable report warns instead of passing as clean — the reason the
  wrong truffleHog went unnoticed for months.
- Each scan declares which exit codes mean **it ran to completion** (all four signal findings
  with a non-zero code, so `0` alone is not that answer). Empty findings from a scan that
  exited any other way annotates an error: truffleHog prints an empty report, logs `unable to
  resolve ref` to stderr and exits 1 when it cannot scan, so "no findings" would otherwise be
  a green check on a scan of nothing. That is what `--fail` (exit 183 on findings) is for.
- truffleHog's raw JSON is **not** echoed (`echo=False`): it contains the matched credential
  in `Raw`, `RawV2` and `SecretParts`, and a workflow log on a public repo is public. The
  parser reads none of those fields — not even `Redacted`, which some detectors leave intact —
  and `audit_scan.py` prints its own per-finding line so a local run still shows something.
- **`--no-verification` is a policy, not a default.** Verification asks each provider's API
  whether a found credential is live, which sends candidate secrets off the runner and into a
  third party's logs. It stays off. The annotations therefore describe findings as unverified
  and say why, rather than implying a live key, and `Verified: true` is still handled for the
  case where the flag is ever changed deliberately.
- Annotations are capped below GitHub's 10-errors/10-warnings-per-step limit by aggregating,
  not truncating: npm reports only direct dependencies, because a transitive advisory appears
  once per path that reaches it.
- `workflow_dispatch` is enabled for ad-hoc audits.

Verify changes with the annotations API, not the step log — the log looks fine either way:

```sh
gh api repos/<owner>/<repo>/actions/runs/<run>/jobs --jq '.jobs[0].id'   # then
gh api repos/<owner>/<repo>/check-runs/<job>/annotations
```

Annotations with no file land on `.github` in that output. That is GitHub anchoring them to
the workflow step, not a bug in the annotation.

### Task runner (any OS)
```sh
just            # list recipes
just install    # sync every unit from its own lock file
just check      # layout rules only
just dev        # backend :8000 + frontend :5173
just test       # full CI-equivalent suite (layout + lint + all tests + frontend build)
just audit      # pip-audit + bandit
just lock       # re-lock every Python unit, then refresh requirements.txt
```

Ruff is configured once at the repo root (`ruff.toml`, inherited by every Python unit — no unit
defines its own `[tool.ruff]`). `just lint-python` passes the three code directories explicitly,
so it never wanders above the repo root.

### Dev container
`.devcontainer/` pins Python 3.11, Node 22, uv, and just, and runs `just install` on create.
Verify changes with `devcontainer up --workspace-folder .` then
`devcontainer exec --workspace-folder . bash -lc 'just test'`.

### CI/CD
GitHub Actions workflows in `.github/workflows/`, one job per unit:
- `ci.yml` — `Layout` (structure rules + their tests), `libs/teacher_ai_core` and
  `projects/backend` on a Python 3.11/3.12 matrix, and `projects/frontend` (eslint, tsc,
  vitest, vite build). Each job caches against its own lock file and runs with
  `working-directory` set to its unit.
- `audit.yml` — weekly security audit (pip-audit against the backend pin list, npm audit for
  the frontend, bandit over `libs` and `projects/backend`, truffleHog v3 over this checkout's
  git history). truffleHog is the pinned Go binary (`TRUFFLEHOG_VERSION` in `audit.yml`) from
  its release install script, **not** the PyPI package of the same name — that one is the v2
  Python tool, takes a git URL, and has no `--fail`. The scans are
  `continue-on-error: true`, so the job never fails a PR — except the `pip install --dry-run`
  gate that checks the pin list is index-resolvable. That one is fatal on purpose: pip-audit
  installs the file into a throwaway venv, so an unresolvable pin list makes it error out
  *before* it scans anything, and `continue-on-error` would paint that as a green check.
- `projects/evals` has no job: a run needs a reachable model and there is no deterministic
  access to one on a runner. Its static gates and its offline tests run under `just test`, and a
  run's report is shared out of band ([D47](docs/explanation/decisions/evals.md)).
- The fastest local equivalent of CI is `just test`.

## Critical gotchas

- **WebSocket URL is hardcoded** in `projects/frontend/src/App.tsx` to a Cloud Run deployment. For local dev, change to `ws://localhost:8000/ws/reason`.
- **Env vars are namespaced per server**: `BE_PORT`/`BE_HOST` for the backend, `FE_PORT`/`FE_HOST` for Vite.
  The backend resolves in `libs/teacher_ai_core/teacher_ai_core/config.py:resolve_bind`
  (unit-tested in `libs/teacher_ai_core/tests/test_config.py`):
  on Cloud Run (`K_SERVICE` set) `PORT` wins over `BE_PORT`; locally `BE_PORT` wins, with `PORT`
  as fallback. Vite never reads `PORT`.
  `FE_ALLOWED_HOSTS` is needed to serve Vite behind a custom DNS name (Vite rejects unknown
  Host headers with 403), and `CORS_ORIGINS` extends the backend's allowed origins.
- **No `.env` files committed.** Backend requires `GOOGLE_CLOUD_PROJECT` + `GOOGLE_CLOUD_LOCATION` for legacy `projects/backend/main.py`, or `LLM_PROVIDER` + `LLM_API_KEY` for `projects/backend/teacher_ai.py`. The `justfile` sets `dotenv-load := true`, so a local `.env` is picked up automatically.
- **Tailwind v4** is in the frontend devDeps but has no config and is not imported in CSS — likely unused.
- **`katex` is pinned by an npm override** (`"overrides": { "katex": "$katex" }` in
  `projects/frontend/package.json`). Removing it resurrects five low-severity `npm audit`
  findings: every KaTeX consumer (`rehype-katex@7`, `remark-math@6` via
  `micromark-extension-math@3`, `react-katex@3`) declares `katex@^0.16` and gets a nested 0.16.x
  copy without the GHSA-238p-pmpm-9mq7 fix, while the direct dependency is 0.19.x. `$katex`
  keeps the override in lockstep with that direct pin — bump it there, not twice.
- **There is no root `pyproject.toml` or `package.json`**, by design. If you find yourself needing
  one, the thing you want is a new unit under `libs/` or `projects/` plus a `justfile` recipe.
- **The system prompt is resolved from the package file**, not the cwd
  (`projects/backend/teacher_ai/standalone.py` → `SYSTEM_PROMPT_PATH`), so `just dev-backend`,
  a bare `python teacher_ai.py` from `projects/backend`, and the container all agree. Do not
  reintroduce `open("System_Prompt.md")`.
- **One Vite config**: `vite.config.ts` (the duplicate `vite.config.js` was removed). Vite
  resolves configs in the order `.js`, `.mjs`, `.ts`, … so a stray `vite.config.js` silently
  wins over the TypeScript one — keep exactly one.
- **`vite.config.ts` is type-checked separately**: it runs in Node, so it lives in
  `tsconfig.node.json` (`types: ["node"]`) rather than `tsconfig.json` (which only includes
  `src`). `npm run typecheck` checks both projects. `@types/node` is required for `process.env`.
- **Node 20 is too old** for this frontend: `vite` requires `^20.19.0 || >=22.12.0` and
  `vitest` 4 requires `^20.0.0 || ^22.0.0 || >=24.0.0`. Node 22 is the pinned target.
- **`uv audit` exists but is experimental** (needs `[tool.uv] preview-features = ["audit-command"]`).
  CI still uses `pip-audit`; `just audit` runs it against `projects/backend/requirements.txt`, so
  only the explicit top-level pins are scanned (use `uv audit` per unit for the full resolved tree).
- **Each Python unit picks its own interpreter** from its own `.venv` — a host with only Python
  3.12 will silently use 3.12 even though `.python-version` says 3.11. CI pins the matrix
  explicitly; locally, run `uv sync --python 3.11` if you need to reproduce a 3.11-only bug.
- **`just` recipes `cd` into the unit.** Running `uv run` at the repo root will not find a
  project; that is the structure working as intended, not a bug.

## Working in increments

A PR's size is judged by its **reviewable** diff, not its commit count. Lockfiles and generated
files do not count toward what a reviewer must read.

- **One theme, one branch.** If the PR title needs "and" twice, split it.
- **Split on the dependency edge, not the commit log.** `uv` → devcontainer is a real dependency
  (`setup.sh` runs `just install` → `uv sync`), so stack those. Configurable binds depends on
  neither — it should not wait behind 1500 lines of `uv.lock`.
- **Verification is the increment boundary.** Run `just test` before every push. A local green
  run beats finding a bad action tag from a red ✗.
- **Never force-push a red commit away.** Add a `fix:` commit instead; the record of which
  change was not self-verifying is worth more than a clean log.
- **Write each theme's docs in that theme's commit.** A "Getting started" section written last
  will mix every theme.
- **State the generated fraction in the PR body**, e.g. "+1466 is `uv.lock`; 542 lines are
  reviewable."

## Architecture

- **Dual-mode entrypoint:** `projects/backend/teacher_ai.py --mode standalone|mcp` (default: standalone).
- **Standalone mode** (`projects/backend/teacher_ai/standalone.py`): FastAPI + WebSocket + LiteLLM. Calls any LLM provider via `LLM_PROVIDER` env var (e.g. `gemini/gemini-2.5-pro`, `openai/gpt-4o`, `anthropic/claude-sonnet-4-20250514`, `ollama/llama3.1`). LiteLLM telemetry disabled by default.
- **Legacy mode** (`projects/backend/main.py`): FastAPI + Vertex AI Gemini. Requires GCP project/location env vars.
- **Shared library** (`libs/teacher_ai_core/`): `config.resolve_bind`, `session_manager.SessionManager`, `settings.Settings`. No FastAPI, no LiteLLM — that is what makes it a lib rather than part of the backend.
- Frontend (`projects/frontend/`): `FlowBoard` component manages ReactFlow graph + d3-force layout + WebSocket client + conversation history sidebar. Custom node type `mathNode` renders KaTeX via `react-markdown` + `remark-math` + `rehype-katex`.
- Node types: `Given`, `Objective`, `Principle`, `Derivation`, `Self-Correction`, `Alternative`, `Final Answer`.
- Probe feature: clicking `?` on a node sends `{"type":"probe","parent_id":"...","content":"..."}` to get an alternative explanation.
