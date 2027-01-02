# Developer tasks across every unit; see docs/how-to/develop-locally.md.

set windows-shell := ["powershell", "-NoProfile", "-Command"]
set dotenv-load := true

backend_dir := "projects/backend"
evals_dir := "projects/evals"
frontend_dir := "projects/frontend"
lib_dir := "libs/teacher_ai_core"
utils_dir := "utils"

# List available recipes
default:
    @just --list

# Verify the local toolchain is present, then sync dependencies
bootstrap:
    #!/usr/bin/env bash
    set -euo pipefail
    missing=0
    command -v uv   > /dev/null || { echo "Missing uv   — https://docs.astral.sh/uv/getting-started/installation/"; missing=1; }
    command -v node > /dev/null || { echo "Missing Node 22+ — https://nodejs.org/"; missing=1; }
    if [ "$missing" -ne 0 ]; then
        echo ""
        echo "Install the tools above, or use the dev container: devcontainer up --workspace-folder ."
        exit 1
    fi
    echo "Toolchain OK: uv $(uv --version | cut -d' ' -f2), node $(node -v)"
    just install

# Sync every unit from its own lock file
install:
    cd {{lib_dir}} && uv sync --locked
    cd {{backend_dir}} && uv sync --locked
    cd {{utils_dir}} && uv sync --locked
    cd {{evals_dir}} && uv sync --locked
    cd {{frontend_dir}} && npm ci

# Fail if the layout drifted or a documentation rule broke (also runs in `test`)
check:
    cd {{utils_dir}} && uv run --locked python check_layout.py ..
    cd {{utils_dir}} && uv run --locked python check_docs.py ..

# Run every eval case; models come from EVALS_TUTOR_MODEL and EVALS_JUDGE_MODEL, or --tutor/--judge
eval label="local" *args:
    cd {{evals_dir}} && uv run --locked python run_evals.py --label {{label}} {{args}}

# Run one eval case by id, which is what a fast loop looks like
eval-case id *args:
    cd {{evals_dir}} && uv run --locked python run_evals.py --case {{id}} --label {{id}} {{args}}

# Several models against the whole set: just eval-sweep "ollama/a:cloud ollama/b:cloud"
eval-sweep models *args:
    @cd {{evals_dir}} && uv run --locked python eval_sweep.py $(printf -- '--model %s ' {{models}}) {{args}}

# Report on results already on disk as markdown; no label means every result
eval-report *args:
    @cd {{evals_dir}} && uv run --locked python report_from_results.py {{args}}

# Test the eval harness itself
eval-test:
    cd {{evals_dir}} && uv run --locked pytest -v

# Run both servers (backend :8000, frontend :5173)
[parallel]
dev: dev-backend dev-frontend

# Backend only on :8000
dev-backend:
    cd {{backend_dir}} && uv run --locked python teacher_ai.py

# Frontend only on :5173 (FE_HOST/FE_PORT come from .env; Vite never reads PORT)
dev-frontend:
    cd {{frontend_dir}} && npm run dev

# Lint, type check, and test every unit the same way CI does
test: check lint test-python test-frontend build-frontend

test-python: test-lib test-backend test-utils test-evals

# pytest for the shared library
test-lib:
    cd {{lib_dir}} && uv run --locked pytest -v

# pytest for the backend
test-backend:
    cd {{backend_dir}} && uv run --locked pytest -v

# pytest for the repo tooling (includes the layout rules)
test-utils:
    cd {{utils_dir}} && uv run --locked pytest -v

# pytest for the eval harness (offline: no model is called)
test-evals:
    cd {{evals_dir}} && uv run --locked pytest -v

# ruff for every Python unit, using the root ruff.toml
lint: lint-python lint-frontend

# One ruff invocation; it finds the root ruff.toml by walking up from each file.
lint-python:
    cd {{utils_dir}} && uv run --locked ruff check ../libs ../projects ../utils

# ruff format for every Python unit
format-python:
    cd {{utils_dir}} && uv run --locked ruff format ../libs ../projects ../utils

# eslint + tsc --noEmit for the frontend
lint-frontend:
    cd {{frontend_dir}} && npm run lint && npm run typecheck

# vitest for the frontend
test-frontend:
    cd {{frontend_dir}} && npm run test

# production build of the frontend
build-frontend:
    cd {{frontend_dir}} && npm run build

# Re-lock Python units and refresh the backend's requirements.txt
lock:
    cd {{lib_dir}} && uv lock
    cd {{backend_dir}} && uv lock
    cd {{utils_dir}} && uv lock
    cd {{evals_dir}} && uv lock
    cd {{utils_dir}} && uv run --no-project python sync_requirements.py

# Security: bandit SAST (non-fatal) then pip-audit, which decides the exit code
audit:
    -uvx bandit -r libs {{backend_dir}} {{evals_dir}} -x "*/.venv,*/tests"
    uvx pip-audit -r {{backend_dir}}/requirements.txt

# Remove generated environments and build output (cross-platform via Python)
clean:
    uv run --no-project python -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ['{{lib_dir}}/.venv', '{{backend_dir}}/.venv', '{{utils_dir}}/.venv', '{{frontend_dir}}/node_modules', '{{frontend_dir}}/dist']]; print('cleaned')"
