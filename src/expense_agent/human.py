"""Human review and the employee notification (POL-4, POL-5, D, F).

Two jobs, no model calls (-5 cells 7 and 8):

- Pause the graph for a manager, then Finance when ``finance_reasons``
  says so, and validate each answer before it is stored.
- Draft the employee's message from the final decision; it is stored,
  never sent.

Who reviews is decided in ``routing``; this module records what they
decided.
"""

import json
import re
from typing import Any, Literal, Self

from langgraph.types import Command, interrupt
from pydantic import BaseModel, ConfigDict, Field, model_validator

from expense_agent.review import (
    DENIAL_IDS,
    POLICY_TEXT,
    ReviewState,
    build_review_message,
)
from expense_agent.routing import finance_reasons

Tier = Literal["manager", "finance"]
DenialId = Literal[*DENIAL_IDS]
POLICY_LINE = re.compile(r"^[-|* ]*(POL-\d+\.\d+)[ |]+(.+?)[ |]*$", re.MULTILINE)
POLICY_RULES = {
    ref: text.replace("*", "").replace(" | ", ": ")
    for ref, text in POLICY_LINE.findall(POLICY_TEXT)
}


class HumanAnswer(BaseModel):
    """What a reviewer submits; the node adds the tier itself (POL-6).

    A denial must cite at least one POL-1 to  POL-3 section (POL-4).
    """

    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "deny"]
    reviewer: str = Field(min_length=1)
    note: str = Field(min_length=1)
    policy_refs: list[DenialId] = Field(  # pyright: ignore[reportInvalidTypeForm]
        default_factory=list
    )

    @model_validator(mode="after")
    def deny_cites_policy(self) -> Self:
        """Reject a denial with no policy citation (POL-4)."""
        if self.decision == "deny" and not self.policy_refs:
            raise ValueError("a denial must cite at least one POL-x.y section")
        return self


def ask_human(state: ReviewState, tier: Tier) -> dict[str, Any]:
    """Pause until a person gives a valid answer, then stamp it with the tier.

    On resume the node runs again from its first line, so nothing before
    ``interrupt`` may cost money for have side effects.
    """
    request = json.loads(build_review_message(state)) | {
        "tier": tier,
        "route_reasons": state["route_reasons"],
        "primary_decision": state["primary_decision"],
        "checker_verdict": state["checker_verdict"],
        "human_decisions": state.get("human_decisions", []),
    }
    # response_schema: an invalid answer is refused and the claim stays open
    answer = interrupt(request, response_schema=HumanAnswer)
    return {"tier": tier} | answer.model_dump()


def manager_node(state: ReviewState) -> dict[str, Any]:
    """Tier 1: record the manager's decision; pass to Finance if needed."""
    decision = ask_human(state, "manager")
    update: dict[str, Any] = {"human_decisions": [decision]}
    reasons = finance_reasons(state, decision["decision"])
    if reasons:
        update["route"] = "finance_review"
        update["route_reasons"] = state["route_reasons"] + reasons
    return update


def finance_node(state: ReviewState) -> dict[str, Any]:
    """Tier 2: record Finance's decision, which is final."""
    return {"human_decisions": [ask_human(state, "finance")]}


def answer_as(
    reviewer: str, decision: str, *policy_refs: str, note: str = "no note given"
) -> Command:
    """Build the resume command a review would submit (stand-ins, tests)."""
    answer = {
        "decision": decision,
        "reviewer": reviewer,
        "note": note,
        "policy_refs": list(policy_refs),
    }
    return Command(resume=answer)


def deciding_human(state: ReviewState) -> dict[str, Any] | None:
    """Return the human decision that settled the claim; None if automatic.

    Raises:
        ValueError: If a human decision is still pending.
    """
    route = state["route"]
    if route.startswith("auto_"):
        return None
    tier = route.removesuffix("_review")
    for human in state.get("human_decisions", []):
        if human["tier"] == tier:
            return human
    raise ValueError(f"still waiting for a {tier} decision")


def final_decision(state: ReviewState) -> str:
    """Return approve or deny only once the last required tier has decided."""
    human = deciding_human(state)
    if human is None:
        return state["route"].removeprefix("auto_")
    return human["decision"]


def denial_refs(state: ReviewState) -> list[str]:
    """Return the sections a denial cites (POL-4).

    A human's citations come first, then the broken rules. The AI's are
    used only for an automatic denial that broke no rule.
    """
    human = deciding_human(state)
    rule_refs = [violation.policy_ref for violation in state["violations"]]
    if human is not None:
        refs = human["policy_refs"] + rule_refs
    elif rule_refs:
        refs = rule_refs
    else:
        ai_refs = state["primary_decision"]["policy_refs"]
        refs = [ref for ref in ai_refs if ref in DENIAL_IDS]
    return list(dict.fromkeys(refs))


def notification_node(state: ReviewState) -> dict[str, Any]:
    """Draft the employee's message and store it; nothing is sent (F).

    Internal signals (confidence, anomaly, models, reviewer notes) stay out.
    """
    claim = state["claim"]
    denied_claim = final_decision(state) == "deny"
    outcome = "denied" if denied_claim else "approved"
    lines = [
        f"To: {claim.employee_id}",
        f"Subject: Expense {claim.claim_id} {outcome}",
        "",
        f"Your {claim.category} expense at {claim.merchant} on "
        f"{claim.expense_date:%B %d, %Y} for ${claim.amount:,.2f} was {outcome}.",
    ]
    if denied_claim:
        lines += ["", "Policy sections:"]
        lines += [f"- {ref} {POLICY_RULES[ref]}" for ref in denial_refs(state)]
    return {"notification_draft": "\n".join(lines)}
