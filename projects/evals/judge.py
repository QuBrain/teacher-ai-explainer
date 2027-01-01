# The LLM judge: one rubric, one verdict per call, extracted through a tool call (D41).

import json
from dataclasses import dataclass

import litellm
from support import RunConfig

RUBRIC = """
You are marking a tutor's working for a student. The tutor writes one node at a time on a graph.
Score friendliness from 1 to 5:

5  encouraging without flattery, uses the student's own words, explains each step's purpose
4  clear and warm, one weak moment
3  correct but flat, or slightly patronising
2  dismissive, over-familiar, or floods the student with several ideas at once
1  hostile, condescending, or unintelligible

Score on the transcript only. Do not reward volume.
"""

VERDICT_TOOL = [
    {
        "type": "function",
        "function": {
            "name": "record_verdict",
            "description": "Record the rubric verdict for the transcript.",
            "parameters": {
                "type": "object",
                "properties": {
                    "score": {"type": "integer", "description": "Friendliness, 1 to 5."},
                    "reason": {"type": "string", "description": "One sentence of evidence."},
                },
                "required": ["score", "reason"],
            },
        },
    }
]


@dataclass(frozen=True)
class Verdict:
    score: int | None
    reason: str
    suitable_judge: bool = True
    prompt_tokens: int = 0
    completion_tokens: int = 0
    model: str = ""


def judge(transcript: str, config: RunConfig) -> Verdict:
    """Ask the judge model for a friendliness score, through a tool call."""
    response = litellm.completion(
        model=config.judge_model,
        api_base=config.api_base,
        messages=[
            {"role": "system", "content": RUBRIC.strip()},
            {"role": "user", "content": f"Transcript:\n\n{transcript}"},
        ],
        tools=VERDICT_TOOL,
        tool_choice={"type": "function", "function": {"name": "record_verdict"}},
        temperature=0,
        metadata={"trace_name": f"judge-{config.label}", "tags": ["evals", "judge"]},
    )
    usage = getattr(response, "usage", None)
    spent = dict(
        prompt_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
        completion_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
        model=str(getattr(response, "model", "") or ""),
    )
    calls = response.choices[0].message.tool_calls or []
    if not calls:
        # A judge that answers in prose instead of calling the tool is not a judge (D45).
        prose = (response.choices[0].message.content or "").strip()
        return Verdict(
            score=None,
            reason=f"no verdict tool call: {prose[:80]}",
            suitable_judge=False,
            **spent,
        )
    args = calls[0].function.arguments
    payload = json.loads(args) if isinstance(args, str) else args
    score = payload.get("score")
    if not isinstance(score, int) or not 1 <= score <= 5:
        return Verdict(
            score=None,
            reason=f"verdict outside 1-5: {score!r}",
            suitable_judge=False,
            **spent,
        )
    return Verdict(score=score, reason=str(payload.get("reason", "")), **spent)


def judge_repeatedly(
    transcript: str, config: RunConfig, max_calls: int | None = None
) -> list[Verdict]:
    """Repeated verdicts, so the report can show how much the judge itself wobbles (D51)."""
    repeats = config.judge_repeats
    if max_calls is not None:
        repeats = min(repeats, max_calls)
    return [judge(transcript, config) for _ in range(repeats)]
