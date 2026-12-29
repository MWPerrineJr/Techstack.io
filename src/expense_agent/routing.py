"""Routing: plain code turns every review signal into a route (POL-5).

No model is called here. The router reads what the rules, the anomaly
pre-pass, Jev and both reviewers stored in state, and lists every reason
a human must look(05 cells 6 and 7). Thresholds come from
``config/policy.yaml``, read once at import.
"""

from typing import Any

from expense_agent.injection import injection_signs
from expense_agent.paths import POLICY_PATH
from expense_agent.policy import load_policy
from expense_agent.review import DENIAL_IDS, ReviewState, Route

ESCALATION = load_policy(POLICY_PATH)["escalation"]
MIN_CONFIDENCE = ESCALATION["min_agent_confidence"]
TYPED_THRESHOLD = ESCALATION["typed_check_threshold"]
FINANCE_THRESHOLD = ESCALATION["finance_review_threshold"]
TYPED_REFS = {"vague_purpose": "POL-5.3", "category_mismatch": "POL-5.4"}
JUDGEMENT_REFS = ("POL-5.3", "POL-5.4")  # vague purpose, category mismatch


def escalation_reasons(state: ReviewState) -> list[str]:
    """List every reason this claim needs a human; empty means none (POL-5)."""
    primary = state["primary_decision"]
    # first, so no later branch can skip it; not a POL section, so no ref
    reasons = [f"SECURITY {sign}" for sign in injection_signs(state["claim"])]
    for flag in state["flags"]:
        if flag.policy_ref.startswith("POL-5."):
            reasons.append(f"{flag.policy_ref} {flag.code}")
    # POL-5.7 adds information only when the rules found nothing to deny
    if state.get("anomaly_flagged") and not state["violations"]:
        reasons.append("POL-5.7 anomaly")

    for name, score in state["typed_checks"]["scores"].items():
        if score < TYPED_THRESHOLD:
            continue
        # a clearer purpose cannot undo a broken rule, so nothing to review
        if name == "vague_purpose" and state["violations"]:
            continue
        reasons.append(f"{TYPED_REFS[name]} {name}")
    if primary.get("parse_failed"):
        return [*reasons, "POL-5.5 primary_unreadable"]
    if primary["decision"] == "review":
        return [*reasons, "POL-4 primary_undecided"]

    checker = state["checker_verdict"]
    if primary["confidence"] < MIN_CONFIDENCE:
        reasons.append("POL-5.5 low_confidence")
    if not checker["agrees"]:
        reasons.append("POL-5.6 disagreement")
    cited = primary["policy_refs"] + checker.get("policy_refs", [])
    reasons += [f"{ref} cited_by_model" for ref in JUDGEMENT_REFS if ref in cited]
    if primary["decision"] == "deny":
        has_section = any(ref in DENIAL_IDS for ref in primary["policy_refs"])
        if not state["violations"] and not has_section:
            reasons.append("POL-4 deny_without_section")
    if primary["decision"] == "approve":
        if state["violations"]:
            reasons.append("POL-4 approve_over_violation")
        for flag in state["flags"]:
            if not flag.policy_ref.startswith("POL-5."):
                reasons.append(f"{flag.policy_ref} {flag.code}")
    return reasons


def router_node(state: ReviewState) -> dict[str, Any]:
    """Route the claim: a human if any reason applies, else automatic.

    The first human stop is always the manager; Finance cones after the
    manager decides (``finance_reasons``, addition D).
    """
    reasons = escalation_reasons(state)
    if reasons:
        return {"route": "manager_review", "route_reasons": reasons}
    decision = state["primary_decision"]["decision"]
    route: Route = "auto_approve" if decision == "approve" else "auto_deny"
    return {"route": route, "route_reasons": []}


def finance_reasons(state: ReviewState, manager_decision: str) -> list[str]:
    """List why Finance must also review; empty means it need not (POL-5).

    Finance sees every item over the threshold, even after a manager
    denial, and any manager approval against the AI or the rules (12-16).
    """
    reasons = []
    if state["claim"].amount > FINANCE_THRESHOLD:
        reasons.append("POL-5 finance_over_threshold")
    ai_denied = state["primary_decision"].get("decision") == "deny"
    if manager_decision == "approve" and (ai_denied or state["violations"]):
        reasons.append("POL-5 manager_override")
    return reasons


def next_step(state: ReviewState) -> str:
    """Return the current route, which names the next edge to follow."""
    return state["route"]
