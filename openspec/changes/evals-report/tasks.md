## 1. Record the reply

- [ ] 1.1 `harness.Call` gains `text: str`; `_call_of` fills it from `choices[0].message.content`
- [ ] 1.2 `harness.Turn` gains `reply`, the joined call texts, truncated per call
- [ ] 1.3 `report.Measurement` gains `reply`; `write` persists it
- [ ] 1.4 Test: a recorder given a prose response leaves the text on the turn

## 2. Name the outcome

- [ ] 2.1 `harness.OUTCOMES` and `Turn.outcome`, derived in `run_turn`
- [ ] 2.2 `no-call` when no completion returned, `no-text` when a call had neither, `prose-reply` when content arrived without a tool call, `tool-call-unparsable` when arguments did not parse
- [ ] 2.3 `Measurement.outcome`; `write` persists it; `turn.error` unchanged
- [ ] 2.4 Test: each of the five outcomes is produced by a stub response, including the zero-call case

## 3. Split the maths check

- [ ] 3.1 Replace `maths-in-derivations` with `derivation-has-maths` and `maths-delimited`
- [ ] 3.2 Read a stored `maths-in-derivations` under its old name so an existing file still reports
- [ ] 3.3 Test: a `Derivation` with a `$`-free LaTeX command fails `maths-delimited` and passes `derivation-has-maths`
- [ ] 3.4 Test: a `Final Answer` of prose fails `derivation-has-maths` only

## 4. Correct the judge numbers

- [ ] 4.1 `judge_median` is computed per case and written into the stored case, not only the run summary
- [ ] 4.2 `judge_spread` becomes the mean within-case spread; add `judge_range` for what it was
- [ ] 4.3 Test: three verdicts of 3, 3, 3 give spread 0; 2, 3, 4 give spread 2

## 5. Read it without the JSON

- [ ] 5.1 Per-case table gains `Judge`, `Why` and `Outcome`; `Why` is the verdict reason cut at the first clause
- [ ] 5.2 Comparison table gains the variant and its sampling, from ticket 1
- [ ] 5.3 A stored case with no `sampling` prints `—`, not the current defaults
- [ ] 5.4 Test: `render` over one stored run contains the reason text and no `judge_median` dash where a score exists

## 6. Document

- [ ] 6.1 D54 in `decisions/evals.md`: the reply and the outcome are recorded because a failure that cannot say what happened cannot be acted on
- [ ] 6.2 D55 in `decisions/evals.md`: `judge_spread` is within a case, because the judge's wobble is the thing being measured
- [ ] 6.3 `README.md`: the checks table gains two rows; the outcome enum is listed
- [ ] 6.4 `docs/how-to/run-an-eval.md`: reading a `prose-reply` row

## 7. Verify

- [ ] 7.1 `just test`
- [ ] 7.2 Re-render the stored results in `results/` and confirm the per-case tables now show scores
- [ ] 7.3 One live case against `ollama/` on a model that previously returned prose, and confirm the report says `prose-reply` rather than `no nodes received`
