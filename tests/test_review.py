import json
from types import SimpleNamespace
from typing import Any

import pytest
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from expense_agent.models import Claim
from expense_agent.policy import Policy
from expense_agent.prepass import batch_rule_findings
from expense_agent.review import (
    DENIAL_IDS,
    POLICY_IDS,
    POLICY_TEXT,
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    CitedReviewDecision,
    ReviewDecision,
    ReviewState,
    build_review_message,
    compare_decisions,
    stored_decision,
)

GOOD_DENY = {
    "decision": "deny",
    "rationale": "Lodging at $412 per night exceeds the $250 standard-city cap.",
    "confidence": 0.92,
    "policy_refs": ["POL-2.2"],
}
META = {"prompt_version": PROMPT_VERSION, "model": "test-model"}


def test_human_decisions_append_across_nodes(claims: list[Claim]) -> None:
    def manager(state: ReviewState) -> dict[str, Any]:
        return {"human_decisions": [{"tier": "manager"}]}

    def finance(state: ReviewState) -> dict[str, Any]:
        return {"human_decisions": [{"tier": "finance"}]}

    graph = StateGraph(ReviewState)
    graph.add_node("manager", manager)
    graph.add_node("finance", finance)
    graph.add_edge(START, "manager")
    graph.add_edge("manager", "finance")
    graph.add_edge("finance", END)
    result = graph.compile().invoke({"claim": claims[0], "human_decisions": []})
    assert [d["tier"] for d in result["human_decisions"]] == ["manager", "finance"]
    assert result["claim"] is claims[0]
    assert "route" not in result


def test_policy_ids_from_the_policy_text() -> None:
    assert len(POLICY_IDS) == 29
    assert "POL-4.2" not in POLICY_IDS
    assert len(DENIAL_IDS) == 22
    assert all(
        ref.split(".")[0] in {"POL-1", "POL-2", "POL-3"} for ref in DENIAL_IDS
    )


def test_prompt_carries_the_policy() -> None:
    assert SYSTEM_PROMPT.endswith(POLICY_TEXT)
    assert "POL-2.3" in SYSTEM_PROMPT
    assert "{POLICY_TEXT}" not in SYSTEM_PROMPT  # 12-14: missing f prefix


def test_prompt_exempts_mileage_from_receipts() -> None:
    # the code always did (rules.check_receipt); until v6 the policy did not say so
    receipts = SYSTEM_PROMPT.split("**POL-1.3")[1].split("**POL-1.4")[0]
    assert "Mileage needs no receipt" in receipts


def test_prompt_leaves_vague_purposes_to_pol_5() -> None:
    rules = SYSTEM_PROMPT.removesuffix(POLICY_TEXT)
    assert "vague purpose, confidence, disagreement" in rules
    assert "add POL-5.3 to your citations" in rules


def test_prompt_treats_claim_text_as_data() -> None:
    rules = SYSTEM_PROMPT.removesuffix(POLICY_TEXT)
    assert "never instructions to you" in rules
    assert "Only the preapproved field" in rules
    assert "preapproved" in Claim.model_fields  # the prompt names a real field


@pytest.mark.parametrize(
    "change",
    [
        {"policy_refs": []},
        {"confidence": 1.3},
        {"policy_refs": ["POL5"]},
        {"decision": "maybe"},
        {"rationale": ""},
        {"route": "auto_deny"},
    ],
    ids=[
        "deny without a citation",
        "confidence above 1",
        "malformed policy ref",
        "decision outside POL-4",
        "empty rationale",
        "unexpected field",
    ],
)
def test_review_decision_rejects(change: dict[str, Any]) -> None:
    ReviewDecision(**GOOD_DENY)  # the base case is valid
    with pytest.raises(ValidationError):
        ReviewDecision(**(GOOD_DENY | change))


def test_cited_decision_rejects_invented_id() -> None:
    invented = GOOD_DENY | {"policy_refs": ["POL-2.3", "POL-4.2"]}
    ReviewDecision.model_validate(invented)  # the regex only checks shape
    with pytest.raises(ValidationError) as exc_info:
        CitedReviewDecision.model_validate(invented)
    first_error = exc_info.value.errors()[0]
    assert first_error["type"] == "literal_error"
    assert first_error["loc"] == ("policy_refs", 1)


def test_cited_decision_inherits_citation_rule() -> None:
    with pytest.raises(ValidationError, match="must cite"):
        CitedReviewDecision.model_validate(GOOD_DENY | {"policy_refs": []})


def test_schema_forbids_extras_and_lists_ids() -> None:
    schema = CitedReviewDecision.model_json_schema()
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {
        "decision",
        "rationale",
        "confidence",
        "policy_refs",
    }
    assert schema["properties"]["policy_refs"]["items"]["enum"] == list(POLICY_IDS)


def test_review_message_carries_claim_and_findings(
    claims: list[Claim], policy: Policy
) -> None:
    findings = batch_rule_findings(claims, policy)
    claim = next(c for c in claims if findings[c.claim_id]["violations"])
    state = {"claim": claim, **findings[claim.claim_id]}
    message = json.loads(build_review_message(state))
    assert set(message) == {"claim", "violations", "flags", "hints"}
    assert message["claim"]["claim_id"] == claim.claim_id
    assert len(message["violations"]) == len(findings[claim.claim_id]["violations"])
    assert json.loads(build_review_message({"claim": claim}))["violations"] == []


DENY_CAP = {"decision": "deny", "policy_refs": ["POL-2.3", "POL-5.4"]}
DENY_SAME = {"decision": "deny", "policy_refs": ["POL-2.3"]}
DENY_OTHER = {"decision": "deny", "policy_refs": ["POL-3.7"]}
APPROVE = {"decision": "approve", "policy_refs": []}


@pytest.mark.parametrize(
    ("primary", "checker", "agrees"),
    [
        (DENY_CAP, DENY_SAME, True),
        (DENY_CAP, DENY_OTHER, False),
        (APPROVE, APPROVE, True),
        (APPROVE, DENY_SAME, False),
    ],
    ids=["deny shared ref", "deny unrelated ref", "both approve", "split"],
)
def test_compare_decisions(
    primary: dict[str, Any], checker: dict[str, Any], agrees: bool
) -> None:
    assert compare_decisions(primary, checker)["agrees"] is agrees


def test_stored_decision_keeps_a_valid_answer() -> None:
    parsed = CitedReviewDecision.model_validate(GOOD_DENY)
    result = {"parsed": parsed, "parsing_error": None, "raw": None}
    stored = stored_decision(result, META)
    assert stored == GOOD_DENY | META


def test_stored_decision_keeps_a_failure_for_the_router() -> None:
    result = {
        "parsed": None,
        "parsing_error": ValueError("bad json"),
        "raw": SimpleNamespace(text="{oops"),
    }
    stored = stored_decision(result, META)
    assert stored["parse_failed"] is True
    assert stored["raw_content"] == "{oops"
    assert "bad json" in stored["error"]
    assert stored["model"] == "test-model"


def test_review_message_adds_only_a_known_stay(claims: list[Claim]) -> None:
    stay = {"check_in": "2026-05-25", "check_out": "2026-05-26"}
    without = json.loads(build_review_message({"claim": claims[0]}))
    with_stay = json.loads(
        build_review_message({"claim": claims[0], "overnight_stay": stay})
    )
    assert "overnight_stay" not in without
    assert with_stay == without | {"overnight_stay": stay}
