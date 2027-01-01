# Drives one case through the real websocket with LiteLLM recorded, for timings and tokens (D40).

import contextlib
import importlib
import json
import os
import queue
import sys
import threading
import time
import tomllib
from dataclasses import dataclass, field
from unittest.mock import patch

from fastapi.testclient import TestClient
from policy import require
from support import CANDIDATES_TOML, RunConfig


@dataclass(frozen=True)
class Case:
    id: str
    subject: str
    difficulty: str
    prompt: str
    expect_first: str
    provokes: str | None = None


@dataclass(frozen=True)
class Call:
    """One completion round trip: what it cost in time and tokens."""

    model: str
    prompt_tokens: int
    completion_tokens: int
    duration_ms: int


@dataclass
class Turn:
    """One case, run once."""

    case: Case
    nodes: list[dict] = field(default_factory=list)
    calls: list[Call] = field(default_factory=list)
    wall_ms: int = 0
    error: str | None = None

    @property
    def model_ms(self) -> int:
        return sum(call.duration_ms for call in self.calls)

    @property
    def prompt_tokens(self) -> int:
        return sum(call.prompt_tokens for call in self.calls)

    @property
    def completion_tokens(self) -> int:
        return sum(call.completion_tokens for call in self.calls)

    @property
    def transcript(self) -> str:
        lines = [f"[{n.get('node_type')}] {n.get('label')}: {n.get('content')}" for n in self.nodes]
        return "\n".join(lines)


@dataclass(frozen=True)
class Settings:
    idle_timeout_s: float
    turn_timeout_s: float
    max_calls: int = 30
    options: dict = field(default_factory=dict)


def load_cases(path=CANDIDATES_TOML) -> list[Case]:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    return [Case(**entry) for entry in raw["case"]]


SAMPLING_KEYS = ("temperature", "top_p", "top_k", "presence_penalty", "frequency_penalty", "think")


def load_settings(path=CANDIDATES_TOML, model: str | None = None) -> Settings:
    """Case timing from cases.toml, with the model's own cap and sampling added (D51)."""
    raw = tomllib.loads(path.read_text(encoding="utf-8")).get("settings", {})
    overrides = {}
    if model:
        from report import load_models, model_settings

        overrides = model_settings(load_models(), model)
    options = {key: overrides[key] for key in SAMPLING_KEYS if key in overrides}
    return Settings(
        idle_timeout_s=float(raw.get("idle_timeout_s", 60)),
        turn_timeout_s=float(raw.get("turn_timeout_s", 300)),
        max_calls=int(overrides.get("max_calls", raw.get("max_calls", 30))),
        options=options,
    )


def _call_of(started: float, response) -> Call:
    usage = getattr(response, "usage", None)
    return Call(
        model=str(getattr(response, "model", "") or ""),
        prompt_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
        completion_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
        duration_ms=int((time.monotonic() - started) * 1000),
    )


def prepare_module(config: RunConfig):
    """Point the backend at the model under test, then import it fresh so its env is read (D40)."""
    require(config.tutor_model)
    provider, _, model = config.tutor_model.partition("/")
    os.environ["LLM_PROVIDER"] = provider
    os.environ["MODEL_NAME"] = model
    os.environ["LLM_URL"] = config.api_base
    os.environ.setdefault("LLM_API_KEY", "unused-for-ollama")
    from teacher_ai import standalone

    return importlib.reload(standalone)


def run_turn(case: Case, config: RunConfig, settings: Settings) -> Turn:
    """Send one prompt and collect nodes until the socket is quiet for the idle timeout."""
    standalone = prepare_module(config)

    recorded: list[Call] = []
    live = standalone.completion
    turn = Turn(case=case)
    inbox: queue.Queue = queue.Queue()
    socket: dict[str, object] = {}
    over_budget = threading.Event()

    def stop() -> None:
        """Tell the backend to cancel, so nothing already queued keeps spending (D40)."""
        ws = socket.get("ws")
        if ws is None or over_budget.is_set():
            return
        over_budget.set()
        try:
            ws.send_text(json.dumps({"type": "cancel"}))
        except Exception:
            pass

    def recorder(*args, **kwargs):
        if len(recorded) >= settings.max_calls:
            # The budget is checked before the call, then the turn is cancelled from here (D40).
            stop()
            raise RuntimeError(f"inference budget spent: {len(recorded)} calls")
        started = time.monotonic()
        # Sampling is applied here because the backend hardcodes its own (D51).
        response = live(*args, **{**kwargs, **settings.options})
        recorded.append(_call_of(started, response))
        return response

    def read_nodes() -> None:
        try:
            # TestClient resolves `completion` from the module at call time; patch first.
            client = TestClient(standalone.app)
            with client.websocket_connect("/ws/reason") as ws:
                socket["ws"] = ws
                ws.send_text(case.prompt)
                while not over_budget.is_set():
                    inbox.put(ws.receive_json())
        except Exception as exc:  # the socket closed, which is how a session ends
            inbox.put(exc)

    started = time.monotonic()
    # `redirect_stdout` swaps the global stream, so the whole turn owns it and restores it (D50).
    with patch.object(standalone, "completion", recorder), contextlib.redirect_stdout(sys.stderr):
        reader = threading.Thread(target=read_nodes, daemon=True)
        reader.start()
        while time.monotonic() - started < settings.turn_timeout_s:
            try:
                item = inbox.get(timeout=settings.idle_timeout_s)
            except queue.Empty:
                break
            if not isinstance(item, dict) or "node_type" not in item:
                break
            turn.nodes.append(item)
            if len(recorded) >= settings.max_calls:
                stop()
                break

    turn.calls = recorded
    turn.wall_ms = int((time.monotonic() - started) * 1000)
    if not turn.nodes:
        turn.error = "no nodes received"
    elif len(recorded) >= settings.max_calls:
        turn.error = f"inference budget spent at {len(recorded)} calls"
    return turn


def describe(turn: Turn) -> str:
    return json.dumps(
        {
            "case": turn.case.id,
            "nodes": len(turn.nodes),
            "calls": len(turn.calls),
            "wall_ms": turn.wall_ms,
            "model_ms": turn.model_ms,
        }
    )
