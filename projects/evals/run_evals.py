# Runs every case against one tutor model and writes a report; see projects/evals/README.md.

import argparse
import sys

import support
from checks import check_turn, failed
from harness import load_cases, load_settings, run_turn
from judge import judge_repeatedly
from policy import NotPermittedError, require
from report import appendix, judge_max_calls, load_prices, measure, summarise, table, write
from support import RunConfig
from tracing import enable_tracing


def build_config(args: argparse.Namespace) -> RunConfig:
    return RunConfig(
        tutor_model=support.pick(args.tutor, support.TUTOR_ENV, support.DEFAULT_TUTOR),
        judge_model=support.pick(args.judge, support.JUDGE_ENV, support.DEFAULT_JUDGE),
        ollama_url=support.pick(
            args.ollama_url, support.OLLAMA_URL_ENV, support.DEFAULT_OLLAMA_URL
        ),
        repeats=support.pick_number(args.repeats, support.REPEATS_ENV, 1),
        judge_repeats=support.pick_number(args.judge_repeats, support.JUDGE_REPEATS_ENV, 3),
        judge=support.pick_switch(args.judge, support.JUDGE_SWITCH_ENV, False),
        label=args.label,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the tutor evals.")
    parser.add_argument(
        "--tutor", default=None, help=f"model under test; {support.TUTOR_ENV} then "
        f"{support.DEFAULT_TUTOR}"
    )
    parser.add_argument(
        "--judge", default=None, help=f"model that scores friendliness; {support.JUDGE_ENV} "
        f"then {support.DEFAULT_JUDGE}"
    )
    parser.add_argument(
        "--ollama-url", default=None, help=f"Ollama base URL; {support.OLLAMA_URL_ENV}"
    )
    parser.add_argument(
        "--repeats", type=int, default=None, help=f"turns per case; {support.REPEATS_ENV} then 1"
    )
    parser.add_argument(
        "--judge-repeats",
        type=int,
        default=None,
        help=f"judge calls per transcript; {support.JUDGE_REPEATS_ENV} then 3",
    )
    parser.add_argument("--label", default="local", help="name of the result file")
    parser.add_argument(
        "--window", default="peak", choices=["peak", "off_peak"], help="which rate prices a run"
    )
    parser.add_argument("--case", action="append", help="only these case ids; repeatable")
    judging = parser.add_mutually_exclusive_group()
    judging.add_argument("--score", dest="judge", action="store_true", default=None,
                         help=f"run the judge; {support.JUDGE_SWITCH_ENV} then on, otherwise off")
    judging.add_argument("--no-score", dest="judge", action="store_false", default=None,
                         help="deterministic checks and timings only")
    args = parser.parse_args(argv)

    config = build_config(args)
    judge_cap = judge_max_calls(config.judge_model)
    try:
        require(config.tutor_model)
        require(config.judge_model)
    except NotPermittedError as refusal:
        print(f"{refusal}\nNothing was run.")
        return 2
    settings = load_settings()
    prices = load_prices()

    if enable_tracing(["evals"]):
        print(f"Tracing to {support.LANGFUSE_ALIASES['LANGFUSE_BASE_URL']} is on.")
    else:
        print("No Langfuse credentials, so tracing is off.")

    measurements = []
    cases = [c for c in load_cases() if not args.case or c.id in args.case]
    for case in cases:
        for repeat in range(config.repeats):
            print(f"{case.id} [{repeat + 1}/{config.repeats}] ...", end=" ", flush=True)
            turn = run_turn(case, config, settings)

            for finding in failed(check_turn(turn)):
                print(f"\n  {finding.check}: {finding.detail}", end="")

            verdicts = []
            if config.judge and turn.nodes:
                verdicts = judge_repeatedly(turn.transcript, config, judge_cap)

            if verdicts and not all(v.suitable_judge for v in verdicts):
                print(f"\n  {config.judge_model} is not a suitable judge: {verdicts[0].reason}",
                      end="")
            measurements.append(measure(turn, verdicts, prices, args.window))
            print(f"done ({len(turn.nodes)} nodes, {turn.wall_ms} ms)")

    if config.judge_is_tutor:
        print(f"\nNote: the judge is the model under test ({config.tutor_model}).")

    print()
    print(table(measurements))
    print()
    for name, value in summarise(measurements).items():
        print(f"  {name}: {value}")

    print()
    for line in appendix(measurements, prices, config.judge_model):
        print(line)

    path = write(
        config.label, measurements, tutor_model=config.tutor_model, judge_model=config.judge_model
    )
    print(f"\nWrote {path}")
    return 1 if any(m.failed_checks or m.error for m in measurements) else 0


if __name__ == "__main__":
    sys.exit(main())
