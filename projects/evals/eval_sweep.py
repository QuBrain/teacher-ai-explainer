# Many models against many cases, run and reported by the model and by the case (D49).

import argparse
import sys

import support
from checks import check_turn, failed
from harness import load_cases, load_settings, run_turn
from judge import judge_repeatedly
from policy import NotPermittedError, require
from report import judge_max_calls, load_prices, write
from support import RunConfig
from tracing import enable_tracing


def build_config(args: argparse.Namespace) -> RunConfig:
    return RunConfig(
        tutor_model="",
        judge_model=support.pick(args.judge, support.JUDGE_ENV, support.DEFAULT_JUDGE),
        ollama_url=support.pick(
            args.ollama_url, support.OLLAMA_URL_ENV, support.DEFAULT_OLLAMA_URL
        ),
        repeats=support.pick_number(args.repeats, support.REPEATS_ENV, 1),
        judge_repeats=support.pick_number(args.judge_repeats, support.JUDGE_REPEATS_ENV, 3),
        judge=support.pick_switch(args.score, support.JUDGE_SWITCH_ENV, False),
    )


def models_from(args: argparse.Namespace) -> list[str]:
    """Every --model, then every EVALS_TUTOR_MODELS entry; each is its own run."""
    listed = list(args.model or [])
    listed.extend(part for part in support.env_list(support.TUTORS_ENV) if part not in listed)
    return listed


def cases_from(args: argparse.Namespace) -> list:
    wanted = set(args.case or [])
    cases = [case for case in load_cases() if not wanted or case.id in wanted]
    unknown = wanted - {case.id for case in cases}
    if unknown:
        raise SystemExit(f"No such case: {', '.join(sorted(unknown))}")
    return cases


def label_for(model: str) -> str:
    """A filename-safe name for a model: ollama/gemma4:cloud -> ollama-gemma4-cloud."""
    return model.replace("/", "-").replace(":", "-")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run every case for several models.")
    parser.add_argument("--model", action="append", help="a tutor model; repeatable")
    parser.add_argument("--case", action="append", help="only these case ids; repeatable")
    parser.add_argument("--judge", default=None, help=f"judge model; {support.JUDGE_ENV}")
    parser.add_argument("--ollama-url", default=None)
    parser.add_argument("--repeats", type=int, default=None)
    parser.add_argument("--judge-repeats", type=int, default=None)
    parser.add_argument("--score", dest="score", action="store_true", default=None)
    parser.add_argument("--no-score", dest="score", action="store_false", default=None)

    args = parser.parse_args(argv)

    models = models_from(args)
    if not models:
        print(
            f"Name a model with --model or {support.TUTORS_ENV}. Nothing was run.",
            file=sys.stderr,
        )
        return 2
    try:
        for model in [*models, support.pick(args.judge, support.JUDGE_ENV, support.DEFAULT_JUDGE)]:
            require(model)
    except NotPermittedError as refusal:
        print(f"{refusal}\nNothing was run.", file=sys.stderr)
        return 2

    config = build_config(args)
    settings = load_settings()
    prices = load_prices()
    cases = cases_from(args)
    judge_cap = judge_max_calls(config.judge_model)
    if enable_tracing(["evals"]):
        print("Tracing is on.", file=sys.stderr)

    written = []
    for model in models:
        config = RunConfig(**{**config.__dict__, "tutor_model": model, "label": label_for(model)})
        measurements = []
        for case in cases:
            for repeat in range(config.repeats):
                print(
                    f"{model} {case.id} [{repeat + 1}/{config.repeats}] ...",
                    end=" ",
                    flush=True,
                    file=sys.stderr,
                )
                turn = run_turn(case, config, settings)
                verdicts = []
                if config.judge and turn.nodes:
                    verdicts = judge_repeatedly(turn.transcript, config, judge_cap)
                for finding in failed(check_turn(turn)):
                    print(f"\n  {finding.check}: {finding.detail}", end="", file=sys.stderr)
                from report import measure

                measurements.append(measure(turn, verdicts, prices))
                print(f"done ({len(turn.nodes)} nodes, {turn.wall_ms} ms)", file=sys.stderr)
        stale = support.RESULTS_DIR / f"{label_for(model)}.json"
        stale.unlink(missing_ok=True)
        path = write(
            label_for(model),
            measurements,
            tutor_model=model,
            judge_model=config.judge_model,
        )
        written.append((model, path, measurements))
        print(f"Wrote {path.name}", file=sys.stderr)

    from report_from_results import main as report_main

    labels = [label_for(model) for model, _, _ in written]
    report_main(labels)
    return 0


if __name__ == "__main__":
    sys.exit(main())
