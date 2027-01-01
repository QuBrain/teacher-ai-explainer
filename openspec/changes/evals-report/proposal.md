## Why

A sweep across eight models produces a document from which almost nothing can be concluded.

**The judge scores a transcript, and the transcript is only ever the graph.** `RUBRIC` in `judge.py:9` asks for friendliness and says "do not reward volume", so it cannot see what made a turn useful or useless. Every scored case in `results/` is a 3, except two `gemma4` outliers (1 and 5); `deepseek-v4.1-flash` returned eight 3s, `gpt-oss:120b` seven. Within-case spread is 0 in 18 of 20 scored cases, so the flatness is the rubric rather than judge noise. `gemma4`'s `confused-student` turn, which spends 30 calls emitting five consecutive "Awaiting Student Input" nodes, is scored the same as a turn that answered. Its `linear-easy`, which appends four `Final Answer` nodes after the answer, is also a 3.

**The sweep discards the model's reply.** `harness._call_of` keeps tokens and duration and drops the text. `beam:cloud` and `gpt-oss:20b-cloud` are 10/10 `no nodes received` at one call each, having spent 2,977 and 8,853 completion tokens that no longer exist; whether they refused the tool or were simply never asked is unknowable from the results.

**Two failures print as one.** `kimi-k3:cloud` has six cases with `calls=0, model_ms=0, cost_usd=0` — the request never reached the model — and four where it did and returned nothing usable. All ten read `no nodes received`.

**`judge_median` is a property, never a field.** `report_from_results.py:93` reads `case.get("judge_median")` from JSON that has no such key, so every per-case row shows `—`, including runs whose summary reports 3.

**`judge_spread` is not what it says.** `report.py:180` computes `max - min` across cases, so a run is described by the gap between its best and worst case, under a name that reads as judge wobble. The judge's own wobble is a within-case number: 0 in 18 of 20 cases here.

**One check name covers two faults.** `maths-in-derivations` merges nine correctly-written LaTeX expressions missing their `$` delimiters with four `Final Answer` nodes that contain no maths at all ("The derivation is complete and verified"). The report prints one word for both.

**`judge_reasons` is stored and read by nothing.** Every verdict's one-sentence evidence is in every result file and appears in no report.

## What Changes

- **NEW**: each turn records `reply` — the assistant text from each call — so "answered in prose instead of calling the tool" is visible and testable.
- **NEW**: a turn that ends without nodes carries an `outcome`: `no-call`, `no-text`, `prose-reply`, `tool-call-unparsable`, or `nodes-present`. The existing `error` string stays for compatibility.
- **NEW**: `judge_median` is written into each stored case, so the per-case tables stop printing `—`.
- **NEW**: `judge_spread` becomes the within-case figure; the cross-case range moves to `judge_range`.
- **BREAKING**: `maths-in-derivations` splits into `derivation-has-maths` and `maths-delimited`. A stored result with the old name is read as the old name.
- **NEW**: the per-case table shows the judge's verdict, its reason, and the outcome, so a report can be read without opening the JSON.
- **NEW**: the comparison table shows each run's variant and its sampling, from ticket 1.

## Capabilities

### New Capabilities
- `turn-diagnosis`: why a turn produced what it produced, recorded per call and per turn.
- `report-attribution`: a report row names the model, the variant and the sampling that produced it.

### Modified Capabilities
- `eval-report`: per-case verdicts and reasons, split maths checks, corrected spread.

## Out of scope

- Changing the rubric. That is a judge decision with its own evidence, and a rubric that separates a waiting room from an answer is worth its own ticket.
- Verifying that a node's mathematics is correct. Still the largest known gap, unchanged here.
- Regenerating the stored results. They are not source.

## Impact

- `projects/evals/harness.py` — record the reply and the outcome
- `projects/evals/checks.py` — the split maths checks
- `projects/evals/report.py` — `judge_median` as a field, `judge_spread` and `judge_range`
- `projects/evals/report_from_results.py` — the tables
- `projects/evals/tests/test_checks.py`
- `docs/explanation/decisions/evals.md` — D54, D55
