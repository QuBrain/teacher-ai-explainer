# Turns LiteLLM's Langfuse callback on from the environment the operator already exports (D43).

import os


def enable_tracing(tags: list[str] | None = None) -> bool:
    """Attach the Langfuse callback when credentials are present, and do nothing when not."""
    from support import export_langfuse_env

    if not export_langfuse_env(os.environ):
        return False
    import langfuse  # noqa: F401  (LiteLLM imports the SDK itself once the callback is named)
    import litellm

    litellm.success_callback = ["langfuse"]
    litellm.failure_callback = ["langfuse"]
    if tags:
        os.environ.setdefault("LANGFUSE_TRACING_ENVIRONMENT", tags[0])
    return True


def traced(model: str, trace_name: str, tags: list[str]) -> dict:
    """The metadata every call carries so a run is filterable in the Langfuse UI."""
    return {"metadata": {"trace_name": trace_name, "tags": tags}, "model": model}
