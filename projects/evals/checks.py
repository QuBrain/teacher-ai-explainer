# The free checks: protocol shape and prompt-standard compliance, no model call involved.

from dataclasses import dataclass

from harness import Turn

ALLOWED_TYPES = {
    "Given",
    "Objective",
    "Principle",
    "Derivation",
    "Self-Correction",
    "Alternative",
    "Final Answer",
}
# The prompt asks for LaTeX in derivations, so a derivation with no math is a drift signal.
MATH_TYPES = {"Derivation", "Final Answer"}


@dataclass(frozen=True)
class Finding:
    check: str
    ok: bool
    detail: str = ""


def check_turn(turn: Turn) -> list[Finding]:
    """Every rule the protocol and System_Prompt.md state, as pass/fail."""
    nodes = turn.nodes
    ids = {n.get("id") for n in nodes}
    parent_ids = [n.get("parent_id") for n in nodes[1:]]
    types = [n.get("node_type") for n in nodes]
    derivations = [n for n in nodes if n.get("node_type") in MATH_TYPES]
    findings = [
        Finding("nodes-present", bool(nodes), f"{len(nodes)} nodes"),
        Finding("first-node-is-given", bool(nodes) and types[0] == turn.case.expect_first,
                str(types[:1])),
        Finding("types-known", all(t in ALLOWED_TYPES for t in types),
                str(sorted({str(t) for t in types} - ALLOWED_TYPES))),
        # Every node after the first must name a parent, or the graph is disconnected.
        Finding("parents-present", all(parent_ids),
                str([n.get("id") for n in nodes[1:] if not n.get("parent_id")])),
        Finding("parents-known", all(p in ids for p in parent_ids if p),
                str([p for p in parent_ids if p and p not in ids])),
        Finding("ids-unique", len({str(n.get("id")) for n in nodes}) == len(nodes),
                f"{len({str(n.get('id')) for n in nodes})} distinct ids for {len(nodes)} nodes"),
        Finding("maths-in-derivations", all("$" in str(n.get("content", "")) for n in derivations),
                str([n.get("id") for n in derivations if "$" not in str(n.get("content", ""))])),
        Finding("labels-present", all(str(n.get("label", "")).strip() for n in nodes),
                str([n.get("id") for n in nodes if not str(n.get("label", "")).strip()])),
    ]
    return findings


def failed(findings: list[Finding]) -> list[Finding]:
    return [finding for finding in findings if not finding.ok]
