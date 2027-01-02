# The Ollama cloud models and the Google ones are the fleet; anything else needs a flag (D44).

import os

# A model is runnable when its Ollama reference ends in ":cloud" or "-cloud", or it is Google.
CLOUD_SUFFIXES = (":cloud", "-cloud")
GOOGLE_PROVIDERS = {"gemini", "google", "google_ai_studio", "vertex_ai"}
FLAG = "LLM_RUN_LOCAL_INFERENCE"


class NotPermittedError(Exception):
    """Raised when a model is outside the fleet and the flag that allows it is not set."""


def is_permitted(model: str, environ: dict[str, str] | None = None) -> bool:
    """Whether this model may be run: cloud, Google, or explicitly allowed by the flag."""
    environ = os.environ if environ is None else environ
    if environ.get(FLAG, "").lower() in {"1", "true", "yes", "on"}:
        return True
    provider, _, name = model.partition("/")
    if provider in GOOGLE_PROVIDERS:
        return True
    return name.endswith(CLOUD_SUFFIXES)


def require(model: str, environ: dict[str, str] | None = None) -> str:
    """Return the model, or raise when running it is not allowed."""
    if not is_permitted(model, environ):
        raise NotPermittedError(
            f"{model}: not a cloud or Google model; set {FLAG}=1 to run local inference"
        )
    return model
