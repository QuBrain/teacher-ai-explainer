# Speed and cost arithmetic, and the JSON a run writes so two prompts can be diffed (D42).

import json
import statistics
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path

from checks import Finding, check_turn, failed
from harness import Turn
from judge import Verdict
from support import MODELS_TOML, PRICES_TOML, RESULTS_DIR


@dataclass(frozen=True)
class Measurement:
    """One turn with its findings, verdicts and derived numbers."""

    case_id: str
    model: str
    subject: str
    difficulty: str
    nodes: int
    calls: int
    wall_ms: int
    model_ms: int
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float | None
    cost_usd_off_peak: float | None
    failed_checks: list[str]
    judge_scores: list[int]
    judge_reasons: list[str]
    judge_suitable: bool
    graph: list[dict]
    judge_tokens: int = 0
    error: str | None = None

    @property
    def judge_median(self) -> float | None:
        """The median verdict; None when there is no verdict, or the judge was unsuitable."""
        scores = [score for score in self.judge_scores if score is not None]
        if not scores or not self.judge_suitable:
            return None
        return statistics.median(scores)


def load_prices(path: Path = PRICES_TOML) -> dict[str, dict]:
    """Flatten provider-qualified names to one row each, then apply declared overrides."""
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    prices = {
        f"{provider}/{model}": row
        for provider, models in raw.items()
        if provider != "override"
        for model, row in models.items()
    }
    for override in raw.get("override", []):
        name = override.pop("model")
        prices[name] = {**override, "basis": override.get("basis", "declared")}
    return prices


def _row(prices: dict, model: str) -> dict:
    """The price row for one model, empty when the model is unknown."""
    row = prices.get(model) or {}
    if not row:
        suffix = model.split("/", 1)[-1]
        row = next((prices[m] for m in prices if m.endswith(suffix)), {})
    return row


def _rates(row: dict, prompt_tokens: int, window: str) -> tuple[float, float] | None:
    """Input and output rates for one call, or None when the provider publishes no rate (D42)."""
    if not row or row.get("unpriced"):
        return None
    if prompt_tokens > 200_000 and "above_200k_input" in row:
        return float(row["above_200k_input"]), float(row["above_200k_output"])
    if window == "off_peak" and "off_peak_input" in row:
        return float(row["off_peak_input"]), float(row["off_peak_output"])
    return float(row["input"]), float(row["output"])


def cost_of(turn: Turn, prices: dict, window: str = "peak") -> float | None:
    """Sum per-call cost from tokens and the rate; None when any call has no published rate."""
    total = 0.0
    for call in turn.calls:
        rates = _rates(_row(prices, call.model), call.prompt_tokens, window)
        if rates is None:
            return None
        input_rate, output_rate = rates
        total += (call.prompt_tokens / 1_000_000) * input_rate
        total += (call.completion_tokens / 1_000_000) * output_rate
    return total


def _rounded(value: float | None) -> float | None:
    return None if value is None else round(value, 6)


def measure(
    turn: Turn, verdicts: list[Verdict], prices: dict, window: str = "peak"
) -> Measurement:
    findings: list[Finding] = check_turn(turn)
    return Measurement(
        case_id=turn.case.id,
        model=turn.calls[0].model if turn.calls else "",
        subject=turn.case.subject,
        difficulty=turn.case.difficulty,
        nodes=len(turn.nodes),
        calls=len(turn.calls),
        wall_ms=turn.wall_ms,
        model_ms=turn.model_ms,
        prompt_tokens=turn.prompt_tokens,
        completion_tokens=turn.completion_tokens,
        cost_usd=_rounded(cost_of(turn, prices, window)),
        cost_usd_off_peak=_rounded(cost_of(turn, prices, "off_peak")),
        failed_checks=[finding.check for finding in failed(findings)],
        judge_scores=[v.score for v in verdicts if v.score is not None],
        judge_reasons=[verdict.reason for verdict in verdicts],
        judge_suitable=all(verdict.suitable_judge for verdict in verdicts),
        judge_tokens=sum(v.prompt_tokens + v.completion_tokens for v in verdicts),
        graph=turn.nodes,
        error=turn.error,
    )


def _total(values: list[float | None]) -> float | None:
    """A total that says "unknown" rather than adding zero for a model with no rate."""
    if not values or any(value is None for value in values):
        return None
    return round(sum(values), 6)


def _money(value: float | None) -> str:
    return "unknown (no published rate)" if value is None else f"${value:.5f}"


def appendix(measurements: list[Measurement], prices: dict, judge_model: str) -> list[str]:
    """What the eval cost to run, kept apart from what the tutor cost (D46)."""
    judge_tokens = sum(m.judge_tokens for m in measurements)
    row = _row(prices, judge_model)
    rate = _rates(row, 0, "peak") if row else None
    judge_usd: float | None = None
    if rate is not None:
        judge_usd = round(judge_tokens / 1_000_000 * max(rate), 6)
    tutor_usd = _total([m.cost_usd for m in measurements])
    judge_calls = sum(1 for m in measurements if m.judge_tokens) * 1
    return [
        "Appendix: what this eval cost to run",
        "",
        f"  judge model        {judge_model}",
        f"  judge calls        {judge_calls}",
        f"  judge tokens       {judge_tokens}",
        f"  judge cost         {_money(judge_usd)}",
        f"  tutor cost         {_money(tutor_usd)}",
        "",
        "  Tutor cost is the measurement. Judge cost is the price of measuring it, and is not",
        "  part of any comparison between models.",
    ]


def summarise(measurements: list[Measurement]) -> dict:
    """The per-run numbers; medians over cases, not over repeats."""
    # Only turns with verdicts from a suitable judge take part in the score summary.
    scored = [m for m in measurements if m.judge_scores and m.judge_suitable]
    return {
        "cases": len(measurements),
        "failed_cases": sum(1 for m in measurements if m.failed_checks or m.error),
        "wall_ms_median": statistics.median(m.wall_ms for m in measurements),
        "model_ms_median": statistics.median(m.model_ms for m in measurements),
        "nodes_median": statistics.median(m.nodes for m in measurements),
        "prompt_tokens_median": statistics.median(m.prompt_tokens for m in measurements),
        "completion_tokens_median": statistics.median(m.completion_tokens for m in measurements),
        "cost_usd_total": _total([m.cost_usd for m in measurements]),
        "cost_usd_off_peak_total": _total([m.cost_usd_off_peak for m in measurements]),
        "off_peak_applies": any(m.cost_usd_off_peak != m.cost_usd for m in measurements),
        "unpriced_cases": sum(1 for m in measurements if m.cost_usd is None),
        "judge_suitable": all(m.judge_suitable for m in measurements),
        "judge_median": statistics.median(m.judge_median for m in scored) if scored else None,
        "judge_spread": (
            max(score for m in scored for score in m.judge_scores)
            - min(score for m in scored for score in m.judge_scores)
            if scored
            else None
        ),
    }


def write(
    label: str,
    measurements: list[Measurement],
    directory: Path = RESULTS_DIR,
    tutor_model: str = "",
    judge_model: str = "",
) -> Path:
    """Persist one run so a later prompt change can be diffed against it."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{label}.json"
    path.write_text(
        json.dumps(
            {
                "label": label,
                "tutor_model": tutor_model,
                "judge_model": judge_model,
                "summary": summarise(measurements),
                "cases": [asdict(m) for m in measurements],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return path


def table(measurements: list[Measurement]) -> str:
    header = (
        f"{'case':22} {'nodes':>5} {'wall_ms':>8} {'model_ms':>8} {'in_tok':>7} {'out_tok':>8} "
        f"{'usd':>9} {'judge':>5}  checks"
    )
    lines = [header, "-" * len(header)]
    for m in measurements:
        judge = str(m.judge_median) if m.judge_median is not None else "-"
        checks = ",".join(m.failed_checks) or ("error" if m.error else "ok")
        cost = "-" if m.cost_usd is None else f"{m.cost_usd:.5f}"
        lines.append(
            f"{m.case_id:22} {m.nodes:>5} {m.wall_ms:>7} {m.model_ms:>7} {m.prompt_tokens:>6} "
            f"{m.completion_tokens:>6} {cost:>8} {judge:>5}  {checks}"
        )
    return "\n".join(lines)


def load_models(path: Path = MODELS_TOML) -> dict:
    """Defaults plus per-model overrides: sampling, thinking and the spend caps (D51)."""
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    return {"defaults": raw.get("defaults", {}), "model": raw.get("model", {})}


def model_settings(settings: dict, model: str) -> dict:
    """One model's settings: its own keys over the defaults."""
    merged = dict(settings.get("defaults", {}))
    merged.update(settings.get("model", {}).get(model, {}))
    return merged


def judge_max_calls(judge_model: str) -> int:
    """The judge's own spend cap, which is separate from and higher than the tutor's (D51)."""
    return int(model_settings(load_models(), judge_model).get("judge_max_calls", 12))
