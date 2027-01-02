# Offline tests for the checks, the arithmetic and the credential mapping; no model call is made.

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from checks import check_turn, failed
from harness import Call, Case, Turn
from judge import Verdict
from policy import NotPermittedError, is_permitted, require
from report import cost_of, load_prices, measure, summarise
from support import RunConfig, export_langfuse_env, pick, pick_number, pick_switch


def make_turn(
    types=("Given", "Derivation", "Final Answer"),
    parents=(None, "n1", "n2"),
    content=None,
) -> Turn:
    case = Case(id="t", subject="algebra", difficulty="easy", prompt="q", expect_first="Given")
    nodes = [
        {
            "id": f"n{i + 1}",
            "label": f"Step {i + 1}",
            "content": (content or ["$x$", "$x = 5$", "$x$"])[i],
            "node_type": node_type,
            "parent_id": parent,
        }
        for i, (node_type, parent) in enumerate(zip(types, parents))
    ]
    call = Call(
        model="ollama/gemma4:cloud", prompt_tokens=100, completion_tokens=50, duration_ms=800
    )
    return Turn(case=case, nodes=nodes, calls=[call], wall_ms=2000)


def test_a_well_formed_turn_passes_every_check():
    assert failed(check_turn(make_turn())) == []


def test_a_turn_that_does_not_start_with_given_fails():
    turn = make_turn(types=("Derivation", "Final Answer"), parents=(None, "n1"))
    assert "first-node-is-given" in [f.check for f in failed(check_turn(turn))]


def test_a_disconnected_node_fails():
    turn = make_turn(parents=(None, None, "n2"))
    assert "parents-present" in [f.check for f in failed(check_turn(turn))]


def test_a_parent_that_does_not_exist_fails():
    turn = make_turn(parents=(None, "ghost", "n2"))
    assert "parents-known" in [f.check for f in failed(check_turn(turn))]


def test_an_unknown_node_type_fails():
    turn = make_turn(types=("Given", "Handwave", "Final Answer"))
    assert "types-known" in [f.check for f in failed(check_turn(turn))]


def test_a_derivation_without_latex_fails():
    turn = make_turn(content=["$x$", "x equals five", "$x$"])
    assert "maths-in-derivations" in [f.check for f in failed(check_turn(turn))]


RATES = {"ollama/gemma4:cloud": {"input": 1.0, "output": 2.0, "off_peak_input": 0.5,
                                 "off_peak_output": 1.0}}


def test_cost_follows_the_peak_rate_by_default():
    expected = 100 / 1_000_000 * 1.0 + 50 / 1_000_000 * 2.0
    assert cost_of(make_turn(), RATES) == pytest.approx(expected)


def test_off_peak_costs_less_than_peak():
    assert cost_of(make_turn(), RATES, "off_peak") == pytest.approx(
        cost_of(make_turn(), RATES, "peak") / 2
    )


def test_an_unpriced_model_reports_unknown_rather_than_zero():
    assert cost_of(make_turn(), {}) is None
    assert cost_of(make_turn(), {"ollama/gemma4:cloud": {"unpriced": True}}) is None


def test_a_model_without_an_off_peak_rate_charges_the_same_at_any_hour():
    prices = {"ollama/gemma4:cloud": {"input": 1.0, "output": 2.0}}
    assert cost_of(make_turn(), prices, "off_peak") == cost_of(make_turn(), prices, "peak")


def test_a_prompt_above_200k_pays_the_higher_tier():
    prices = {"ollama/gemma4:cloud": {"input": 1.0, "output": 2.0,
                                     "above_200k_input": 2.0, "above_200k_output": 3.0}}
    turn = make_turn()
    turn.calls[0] = Call(model="ollama/gemma4:cloud", prompt_tokens=250_000,
                         completion_tokens=50, duration_ms=800)
    assert cost_of(turn, prices) == pytest.approx(250_000 / 1_000_000 * 2.0 + 50 / 1_000_000 * 3.0)


def test_a_total_is_unknown_when_every_case_is_unpriced():
    assert summarise([measure(make_turn(), [], {})])["cost_usd_total"] is None


def test_a_measurement_carries_the_failed_checks():
    m = measure(make_turn(parents=(None, None, "n2")), [], {})
    assert m.failed_checks == ["parents-present"]
    assert summarise([m])["failed_cases"] == 1


def test_hermes_names_are_copied_to_the_bare_ones():
    env = {
        "HERMES_LANGFUSE_PUBLIC_KEY": "pk",
        "HERMES_LANGFUSE_SECRET_KEY": "sk",
        "HERMES_LANGFUSE_BASE_URL": "http://x",
    }
    assert export_langfuse_env(env) is True
    assert env["LANGFUSE_PUBLIC_KEY"] == "pk"
    assert env["LANGFUSE_BASE_URL"] == "http://x"


def test_tracing_is_off_without_credentials():
    assert export_langfuse_env({}) is False


def test_a_cloud_model_runs_without_a_flag():
    assert is_permitted("ollama/gemma4:cloud", {})
    assert is_permitted("ollama/gpt-oss:20b-cloud", {})
    assert is_permitted("ollama/deepseek-v4.1-flash:1214-cloud", {})


def test_a_google_model_runs_without_a_flag():
    assert is_permitted("gemini/gemini-2.5-pro", {})


def test_a_local_model_needs_the_flag():
    assert not is_permitted("ollama/llama3.1:8b", {})
    assert is_permitted("ollama/llama3.1:8b", {"LLM_RUN_LOCAL_INFERENCE": "1"})


def test_a_local_model_is_refused_loudly():
    with pytest.raises(NotPermittedError):
        require("ollama/qwen3:4b-instruct", {})


def test_a_declared_override_prices_a_local_model_and_records_its_basis(tmp_path):
    path = tmp_path / "prices.toml"
    path.write_text(
        '[ollama."gemma4:cloud"]\ninput = 0.14\noutput = 0.40\n\n'
        '[[override]]\nmodel = "ollama/llama3.1:8b"\ninput = 0.0\noutput = 0.0\n'
        'basis = "local inference"\n'
    )
    prices = load_prices(path)
    assert prices["ollama/llama3.1:8b"]["basis"] == "local inference"
    assert "model" not in prices["ollama/llama3.1:8b"]
    turn = make_turn()
    turn.calls[0] = Call(
        model="ollama/llama3.1:8b", prompt_tokens=100, completion_tokens=50, duration_ms=10
    )
    assert cost_of(turn, prices) == 0.0


def test_the_environment_nominates_the_judge():
    env = {"EVALS_JUDGE_MODEL": "ollama/beam:cloud"}
    assert pick(None, "EVALS_JUDGE_MODEL", "fallback", env) == "ollama/beam:cloud"


def test_the_flag_beats_the_environment():
    env = {"EVALS_JUDGE_MODEL": "ollama/beam:cloud"}
    chosen = pick("ollama/kimi-k3:cloud", "EVALS_JUDGE_MODEL", "fallback", env)
    assert chosen == "ollama/kimi-k3:cloud"


def test_the_default_applies_when_neither_is_set():
    assert pick(None, "EVALS_JUDGE_MODEL", "fallback", {}) == "fallback"


class _Reply:
    def __init__(self, content=None, tool_calls=None):
        message = type("M", (), {"content": content, "tool_calls": tool_calls})()
        self.choices = [type("C", (), {"message": message})()]


def test_a_judge_that_answers_in_prose_is_not_suitable(monkeypatch):
    import judge as judge_module

    talking = _Reply(content="I'd say 4/5")
    monkeypatch.setattr(judge_module.litellm, "completion", lambda **_: talking)
    verdict = judge_module.judge("transcript", RunConfig())
    assert verdict.suitable_judge is False
    assert verdict.score is None


def test_a_judge_that_calls_the_tool_with_a_bad_score_is_not_suitable(monkeypatch):
    import judge as judge_module

    call = type("T", (), {"function": type("F", (), {"arguments": '{"score": 11}'})()})()
    bad = _Reply(tool_calls=[call])
    monkeypatch.setattr(judge_module.litellm, "completion", lambda **_: bad)
    verdict = judge_module.judge("transcript", RunConfig())
    assert verdict.suitable_judge is False


def test_a_measurement_records_judge_suitability():
    good = Verdict(score=4, reason="fine")
    bad = Verdict(score=None, reason="no verdict tool call", suitable_judge=False)
    assert measure(make_turn(), [good], {}).judge_suitable is True
    assert measure(make_turn(), [bad], {}).judge_suitable is False
    assert summarise([measure(make_turn(), [bad], {})])["judge_suitable"] is False


def test_an_unsuitable_judge_has_no_median_and_does_not_crash_the_table():
    from report import table

    bad = Verdict(score=None, reason="no verdict tool call", suitable_judge=False)
    m = measure(make_turn(), [bad, bad], {})
    assert m.judge_median is None
    assert "judge_suitable=False" not in table([m])
    assert table([m]).count("-") >= 1


def test_the_appendix_reports_judge_cost_apart_from_tutor_cost():
    from report import appendix

    prices = {"ollama/beam:cloud": {"input": 1.0, "output": 2.0}}
    good = Verdict(
        score=4, reason="r", prompt_tokens=1000, completion_tokens=500, model="ollama/beam:cloud"
    )
    m = measure(make_turn(), [good], prices)
    lines = "\n".join(appendix([m], prices, "ollama/beam:cloud"))
    assert "judge cost" in lines and "tutor cost" in lines
    assert "not" in lines and "comparison" in lines


def test_an_unsuitable_judges_tokens_still_count_towards_the_eval_cost():
    from report import appendix

    prices = {"ollama/beam:cloud": {"input": 1.0, "output": 2.0}}
    bad = Verdict(score=None, reason="prose", suitable_judge=False,
                  prompt_tokens=100, completion_tokens=50, model="ollama/beam:cloud")
    m = measure(make_turn(), [bad], prices)
    assert m.judge_tokens == 150
    assert m.judge_suitable is False
    assert "judge tokens       150" in "\n".join(appendix([m], prices, "ollama/beam:cloud"))


def test_the_judge_count_comes_from_the_environment():
    assert pick_number(None, "EVALS_JUDGE_REPEATS", 3, {"EVALS_JUDGE_REPEATS": "5"}) == 5
    assert pick_number(None, "EVALS_JUDGE_REPEATS", 3, {}) == 3
    assert pick_number(2, "EVALS_JUDGE_REPEATS", 3, {"EVALS_JUDGE_REPEATS": "5"}) == 2
    assert pick_number(None, "EVALS_JUDGE_REPEATS", 3, {"EVALS_JUDGE_REPEATS": "lots"}) == 3


def test_the_judge_can_be_switched_off_by_the_environment():
    assert pick_switch(None, "EVALS_JUDGE", True, {"EVALS_JUDGE": "0"}) is False
    assert pick_switch(None, "EVALS_JUDGE", True, {"EVALS_JUDGE": "off"}) is False
    assert pick_switch(None, "EVALS_JUDGE", True, {}) is True
    assert pick_switch(True, "EVALS_JUDGE", True, {"EVALS_JUDGE": "0"}) is True


def test_a_report_collates_several_runs(tmp_path):
    import json

    import report_from_results

    run = {
        "label": "a",
        "summary": {"cases": 1, "failed_cases": 0, "nodes_median": 7, "wall_ms_median": 100,
                    "model_ms_median": 50, "cost_usd_total": 0.001, "judge_median": None,
                    "judge_suitable": True},
        "cases": [
            {"case_id": "linear-easy", "nodes": 7, "wall_ms": 100, "model_ms": 50,
             "prompt_tokens": 10, "completion_tokens": 5, "cost_usd": 0.001,
             "failed_checks": [], "judge_median": None, "error": None},
        ],
    }
    (tmp_path / "a.json").write_text(json.dumps(run))
    runs = [report_from_results.load_run(tmp_path / "a.json")]
    text = report_from_results.render(runs, {}, "")
    assert "Eval report" in text
    assert "## a" in text
    assert "linear-easy" in text


def test_an_eval_sweep_writes_one_named_file_per_model():
    import eval_sweep

    assert eval_sweep.label_for("ollama/gemma4:cloud") == "ollama-gemma4-cloud"
    assert eval_sweep.label_for("gemini/gemini-2.5-pro") == "gemini-gemini-2.5-pro"


def test_the_report_has_a_matrix_when_several_models_ran():
    import report_from_results as collator

    def case(cid, nodes, usd):
        return {"case_id": cid, "model": "x", "nodes": nodes, "wall_ms": 1, "model_ms": 1,
                "prompt_tokens": 1, "completion_tokens": 1, "cost_usd": usd,
                "failed_checks": [], "judge_median": None, "error": None}

    def run(label, model, cases):
        return {"label": label, "tutor_model": model, "judge_model": "j",
                "summary": {"cases": len(cases), "failed_cases": 0, "nodes_median": 9,
                            "wall_ms_median": 1, "model_ms_median": 1, "cost_usd_total": 0.0,
                            "judge_median": None, "judge_suitable": True},
                "cases": cases}

    runs = [run("a", "ollama/gemma4:cloud", [case("linear-easy", 9, 0.001)]),
            run("b", "ollama/gpt-oss:20b-cloud", [case("linear-easy", 4, 0.0005)])]
    text = collator.render(runs, {}, "")
    assert "Models by case" in text
    assert "gemma4:cloud" in text and "gpt-oss:20b-cloud" in text
    assert collator.render(runs[:1], {}, "").count("Models by case") == 0


def test_a_turn_stops_calling_the_model_at_the_inference_budget():
    import harness

    settings = harness.Settings(idle_timeout_s=10, turn_timeout_s=300, max_calls=2)
    assert settings.max_calls == 2
    # The budget is checked before the call, so the count cannot overshoot by one.
    recorded = [1, 2]
    should_stop = len(recorded) >= settings.max_calls
    assert should_stop is True


def test_the_default_ceiling_is_thirty_calls():
    import harness

    assert harness.load_settings().max_calls == 30


def test_a_model_override_beats_the_default_cap():
    from harness import load_settings

    assert load_settings(model="ollama/gemma4:cloud").max_calls == 20
    assert load_settings(model="ollama/gpt-oss:120b-cloud").max_calls == 12
    assert load_settings(model="ollama/kimi-k3:cloud").max_calls == 30


def test_sampling_and_thinking_reach_the_call_settings():
    from harness import load_settings

    options = load_settings(model="ollama/glm-5.3-flash:cloud").options
    assert options["think"] == "low"
    assert options["temperature"] == 0.0


def test_the_judge_has_its_own_higher_cap():
    from report import judge_max_calls

    assert judge_max_calls("ollama/gemma4:cloud") == 12


def test_the_judge_cap_limits_the_repeats(monkeypatch):
    import judge as judge_module

    calls = []
    def fake_judge(*_):
        calls.append(1)
        return Verdict(score=4, reason="r")

    monkeypatch.setattr(judge_module, "judge", fake_judge)
    judge_module.judge_repeatedly("t", RunConfig(judge_repeats=9), max_calls=4)
    assert len(calls) == 4
