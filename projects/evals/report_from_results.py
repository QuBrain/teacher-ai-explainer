# Turns stored results into one markdown document, for a file or a pull request (D48).

import argparse
import json
import sys
from pathlib import Path

from report import appendix, load_prices
from support import RESULTS_DIR


def load_run(path: Path) -> dict:
    """One result file, as written by run_evals.py or eval_sweep.py."""
    return json.loads(path.read_text(encoding="utf-8"))


def runs_in(directory: Path) -> list[Path]:
    """Every result file, newest last, so a report without arguments covers the latest work."""
    return sorted(directory.glob("*.json"), key=lambda path: path.stat().st_mtime)


def _cell(value, places: int = 5) -> str:
    if value is None:
        return "—"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, float):
        return f"{value:.{places}f}"
    return str(value)


def _verdict(case: dict) -> str:
    if case.get("error"):
        return case["error"]
    failed = case.get("failed_checks") or []
    return ", ".join(failed) or "ok"


def comparison(runs: list[dict]) -> list[str]:
    """One row per run: the model, how much of the set ran, and how it did."""
    lines = [
        "| Run | Tutor model | Cases | Failed | Nodes | Wall ms | Model ms | USD | Judge |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for run in runs:
        s = run.get("summary", {})
        lines.append(
            f"| {run['label']} | `{run.get('tutor_model') or '?'}` | {s.get('cases', 0)} "
            f"| {s.get('failed_cases', 0)} | {_cell(s.get('nodes_median'), 1)} "
            f"| {_cell(s.get('wall_ms_median'), 1)} | {_cell(s.get('model_ms_median'), 1)} "
            f"| {_cell(s.get('cost_usd_total'))} | {_cell(s.get('judge_median'))} |"
        )
    return lines


def matrix(runs: list[dict]) -> list[str]:
    """A case per row and a model per column, so one case can be read across models."""
    models = [run.get("tutor_model") or run["label"] for run in runs]
    cases_per_run = [len(run.get("cases", [])) for run in runs]
    models = [
        f"{model.split('/')[-1]} ({count})" for model, count in zip(models, cases_per_run)
    ]
    case_ids: list[str] = []
    for run in runs:
        for case in run["cases"]:
            if case["case_id"] not in case_ids:
                case_ids.append(case["case_id"])
    header = "| Case | " + " | ".join(f"`{model}`" for model in models) + " |"
    lines = [header, "|" + "---|" * (len(models) + 1)]
    for case_id in case_ids:
        cells = []
        for run in runs:
            case = next((c for c in run["cases"] if c["case_id"] == case_id), None)
            if case is None:
                cells.append("—")
                continue
            mark = "ok" if _verdict(case) == "ok" else "fail"
            cells.append(f"{case['nodes']} nodes, {_cell(case.get('cost_usd'))} — {mark}")
        lines.append(f"| {case_id} | " + " | ".join(cells) + " |")
    return lines


def cases_table(run: dict) -> list[str]:
    """Every case in one run, with the model that produced it and what failed."""
    lines = [
        "| Case | Nodes | Wall ms | Model ms | In tok | Out tok | USD | Judge | Result |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for case in run.get("cases", []):
        lines.append(
            f"| {case['case_id']} | {case['nodes']} | {case['wall_ms']} | {case['model_ms']} "
            f"| {case['prompt_tokens']} | {case['completion_tokens']} "
            f"| {_cell(case.get('cost_usd'))} | {_cell(case.get('judge_median'))} "
            f"| {_verdict(case)} |"
        )
    return lines


def render(runs: list[dict], prices: dict, judge_model: str = "") -> str:
    """The whole document: comparison, the model-by-case matrix, each run, then the appendix."""
    parts = ["# Eval report", "", "## Runs", "", *comparison(runs), ""]
    if len(runs) > 1:
        parts.extend(["## Models by case", "", *matrix(runs), ""])
    for run in runs:
        tutor = run.get("tutor_model") or "?"
        judge = run.get("judge_model") or "?"
        parts.extend([f"## {run['label']}", "", f"Tutor `{tutor}`, judge `{judge}`.", ""])
        parts.extend(cases_table(run))
        parts.append("")
    judge = judge_model or (runs[0].get("judge_model") or "")
    if judge:
        stored = [_stored(case) for run in runs for case in run.get("cases", [])]
        parts.extend(["## Appendix: eval cost", "", "```"])
        parts.extend(appendix(stored, prices, judge))
        parts.append("```")
        parts.append("")
    return "\n".join(parts)


def _stored(case: dict):
    """The fields the appendix reads, defaulted so an older result file still works."""

    class Stored:
        judge_scores = case.get("judge_scores") or []
        judge_suitable = case.get("judge_suitable", True)
        judge_tokens = case.get("judge_tokens", 0)
        cost_usd = case.get("cost_usd")

    return Stored()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report on eval results already on disk.")
    parser.add_argument("labels", nargs="*", help="result labels; default every file")
    parser.add_argument("--dir", default=str(RESULTS_DIR), help="where results live")
    args = parser.parse_args(argv)

    directory = Path(args.dir)
    if args.labels:
        paths = [directory / f"{label}.json" for label in args.labels]
    else:
        paths = runs_in(directory)
    missing = [path for path in paths if not path.exists()]
    if missing:
        print("No such result: " + ", ".join(str(path) for path in missing), file=sys.stderr)
        return 2
    if not paths:
        print(f"No results in {directory}. Run `just eval <label>` first.", file=sys.stderr)
        return 2

    print(render([load_run(path) for path in paths], load_prices()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
