## Context

Ticket 1 leaves a result file that names its variant and its sampling. It still cannot say why a turn failed, and its report still prints `—` where a verdict belongs. This ticket makes the stored evidence legible.

## Goals

- A `no nodes received` row says what the model actually sent.
- A report can be read without opening the JSON beneath it.
- One check name means one fault.

## Decisions

### Record the reply, not the request

`recorder` already sees every `ModelResponse`. `_call_of` keeps tokens and duration; it gains `text`, the `choices[0].message.content` that was thrown away. The per-turn `reply` is the join of those, truncated per call to keep a stored file near its current size.

The request is not stored: it is a function of the prompt, which is in git, and the sampling, which ticket 1 records. The response is not reproducible and has to be kept.

**Rejected**: storing the full `messages` list per call. It duplicates the system prompt thirty times and triples the file size to say something the prompt already says.

### An outcome is a small enum, not prose

```python
OUTCOMES = {"nodes-present", "no-call", "no-text", "prose-reply", "tool-call-unparsable"}
```

- `no-call` — the turn ended before any completion returned. `kimi-k3:cloud`'s six zero-call cases.
- `no-text` — a call returned, with neither tool call nor content.
- `prose-reply` — content but no tool call. The model answered; the harness dropped it.
- `tool-call-unparsable` — a tool call whose arguments did not parse.

`turn.error` stays as it is, because `failed_cases` counts on it and a stored file may be read by an older report.

### `judge_spread` is within a case; the range across cases is `judge_range`

`judge_spread` becomes the mean within-case spread — one number for how much the judge wobbles when asked the same question twice. `judge_range` is the cross-case `max - min` it was, kept because it is genuinely useful and was only misnamed.

### Split the maths check at the fault, not at the node type

`derivation-has-maths` fails when a `Derivation` or `Final Answer` contains no `$...$` at all. `maths-delimited` fails when a node contains a LaTeX command (`\\int`, `\\frac`, `\\text`, `\\begin`) outside a `$...$` span.

Nine of the thirteen stored failures are the second kind and four the first, and they need different fixes: the first is a model that closed the reasoning instead of answering, the second is a model that wrote correct LaTeX without delimiters.

A stored result carrying the old `maths-in-derivations` name is reported under that name, so an old file still reads.

### The per-case table carries the verdict and its reason

```
| Case | Nodes | Wall ms | USD | Judge | Why | Outcome |
```

The reason is the verdict's own one-sentence evidence, truncated to the first clause. It is already recorded and currently reaches no report.

**Rejected**: a separate verdicts section. It would be read by nobody and would double the document length to say what the row already says.

## Risks

- **The report grows.** It is already the longest artefact this work produces. Truncating the reason to one clause and keeping one section per run holds it near its current length; `check_docs.py` caps a document at 2,000 words and the report is generated, so it is exempt, but a generated document nobody reads is still a failure.
- **A new check name invalidates a comparison** against a stored run. Result files are git-ignored, so the cost is one rerun.
- **`judge_median` as a field duplicates** the property of the same name in `report.Measurement`. The field is written from the property; the property stays, so no caller changes.
