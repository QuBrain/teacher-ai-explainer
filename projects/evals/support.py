# Where the harness looks at an Ollama or Langfuse on the local network, and how to run a turn.

import os
from dataclasses import dataclass
from pathlib import Path

CANDIDATES_TOML = Path(__file__).resolve().parent / "cases.toml"
PRICES_TOML = Path(__file__).resolve().parent / "prices.toml"
MODELS_TOML = Path(__file__).resolve().parent / "models.toml"
RESULTS_DIR = Path(__file__).resolve().parent / "results"

DEFAULT_TUTOR = "ollama/gpt-oss:120b-cloud"
DEFAULT_JUDGE = "ollama/gemma4:cloud"
DEFAULT_OLLAMA_URL = "http://localhost:11434"

# Environment names for the two models, checked when no flag names one (D45).
TUTOR_ENV = "EVALS_TUTOR_MODEL"
JUDGE_ENV = "EVALS_JUDGE_MODEL"
OLLAMA_URL_ENV = "EVALS_OLLAMA_URL"
JUDGE_REPEATS_ENV = "EVALS_JUDGE_REPEATS"
JUDGE_SWITCH_ENV = "EVALS_JUDGE"
TUTORS_ENV = "EVALS_TUTOR_MODELS"
REPEATS_ENV = "EVALS_REPEATS"

TRUTHY = {"1", "true", "yes", "on"}
FALSY = {"0", "false", "no", "off"}

# Hermes names its Langfuse credentials with a prefix; LiteLLM reads the bare ones (D43).
LANGFUSE_ALIASES = {
    "LANGFUSE_PUBLIC_KEY": "HERMES_LANGFUSE_PUBLIC_KEY",
    "LANGFUSE_SECRET_KEY": "HERMES_LANGFUSE_SECRET_KEY",
    "LANGFUSE_BASE_URL": "HERMES_LANGFUSE_BASE_URL",
}


def export_langfuse_env(environ: dict[str, str] | None = None) -> bool:
    """Copy Hermes-prefixed Langfuse settings to the names LiteLLM reads; true when on."""
    environ = os.environ if environ is None else environ
    for plain, prefixed in LANGFUSE_ALIASES.items():
        if not environ.get(plain) and environ.get(prefixed):
            environ[plain] = environ[prefixed]
    return all(environ.get(name) for name in LANGFUSE_ALIASES)


def env_list(env: str, environ: dict[str, str] | None = None) -> list[str]:
    """A comma-separated environment variable as a list, blank entries dropped."""
    environ = os.environ if environ is None else environ
    return [part.strip() for part in environ.get(env, "").split(",") if part.strip()]


def pick(flag: str | None, env: str, default: str, environ: dict[str, str] | None = None) -> str:
    """The first of: the command line, then the environment, then the built-in default."""
    environ = os.environ if environ is None else environ
    return flag or environ.get(env) or default


def pick_number(
    flag: int | None, env: str, default: int, environ: dict[str, str] | None = None
) -> int:
    """The same precedence as pick, for a count; an unreadable value falls back to the default."""
    environ = os.environ if environ is None else environ
    if flag is not None:
        return flag
    try:
        return int(environ.get(env, ""))
    except ValueError:
        return default


def pick_switch(flag: bool, env: str, default: bool, environ: dict[str, str] | None = None) -> bool:
    """A boolean from a flag that defaults to None, then the environment, then the default."""
    environ = os.environ if environ is None else environ
    if flag is not None:
        return flag
    value = environ.get(env, "").strip().lower()
    if value in TRUTHY:
        return True
    if value in FALSY:
        return False
    return default


@dataclass(frozen=True)
class RunConfig:
    """Everything a run needs that is not a case or a price."""

    tutor_model: str = DEFAULT_TUTOR
    judge_model: str = DEFAULT_JUDGE
    ollama_url: str = DEFAULT_OLLAMA_URL
    repeats: int = 1
    judge_repeats: int = 3
    judge: bool = False
    label: str = "local"

    @property
    def api_base(self) -> str:
        return self.ollama_url

    @property
    def judge_is_tutor(self) -> bool:
        return self.judge_model == self.tutor_model

    @property
    def tracing(self) -> bool:
        return export_langfuse_env()
