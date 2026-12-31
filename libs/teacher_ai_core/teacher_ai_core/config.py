"""Environment-driven server configuration."""

import os

DEFAULT_HOST = "0.0.0.0"  # nosec B104 — every-interface bind is the deployed behaviour; see libs/teacher_ai_core/README.md


def resolve_bind(env=None):
    """Resolve the backend bind address and port, and the order the two port variables win in."""
    env = os.environ if env is None else env
    if env.get("K_SERVICE"):
        port = env.get("PORT") or env.get("BE_PORT") or "8000"
    else:
        port = env.get("BE_PORT") or env.get("PORT") or "8000"
    return env.get("BE_HOST") or DEFAULT_HOST, int(port)
