import re
from typing import Any

import pytest
from pydantic import ValidationError

from expense_agent.human import (
    POLICY_RULES,
    HumanAnswer,
    answer_as,
    deciding_human,
    final_decision,
    notification_node,
)
from expense_agent.models import Claim, Violation
from expense_agent.review import POLICY_IDS

OVER_CAP = Violation(
    claim_id="C-TEST", policy_ref="POL-2.3", code="over_cap", detail="test"
)
APPROVE_AI = {"decision": "approve", "confidence": 0.95, "policy_refs": []}
DENY_AI = {
    "decision": "deny",
    "confidence": 0.95,
    "policy_refs": ["POL-2.3", "POL-5.4"],
    "model": "gpt-test",
}
MANAGER_YES = {
    "tier": "manager",
    "decision": "approve",
    "reviewer": "M. Lee",
    "note": "looks fine",
    "policy_refs": [],
}
MANAGER_NO = MANAGER_YES | {
    "decision": "deny",
    "note": "personal trip",
    "policy_refs": ["POL-3.2"],
}
FINANCE_NO = {
    "tier": "finance",
    "decision": "deny",
    "reviewer": "F. Cruz",
    "note": "over budget",
    "policy_refs": ["POL-2.4"],
}
FINANCE_OVERRULES = {
    "route": "finance_review",
    "violations": [OVER_CAP],
    "primary_decision": DENY_AI,
    "human_decisions": [MANAGER_YES, FINANCE_NO],
}


@pytest.fixture(name="small")
def small_fixture(claims: list[Claim]) -> dict[str, Any]:
    return {
        "claim": claims[0].model_copy(update={"amount": 70.0}),
        "violations": [],
        "flags": [],
        "primary_decision": APPROVE_AI,
    }


def test_valid_answer_passes() -> None:
    answer = HumanAnswer(
        decision="deny", reviewer="M. Lee", note="test", policy_refs=["POL-2.3"]
    )
    assert answer.policy_refs == ["POL-2.3"]


@pytest.mark.parametrize(
    ("answer", "loc", "error_type"),
    [
        ({"decision": "maybe"}, ("decision",), "literal_error"),
        ({"decision": "deny"}, (), "value_error"),
        (
            {"decision": "deny", "policy_refs": ["POL-5.1"]},
            ("policy_refs", 0),
            "literal_error",
        ),
        ({"decision": "approve", "note": ""}, ("note",), "string_too_short"),
    ],
    ids=["not a decision", "deny, no citation", "deny, cites POL-5", "empty note"],
)
def test_bad_answer_refused(
    answer: dict[str, Any], loc: tuple[Any, ...], error_type: str
) -> None:
    with pytest.raises(ValidationError) as exc_info:
        HumanAnswer.model_validate({"reviewer": "M. Lee", "note": "test"} | answer)
    first_error = exc_info.value.errors()[0]
    assert (first_error["loc"], first_error["type"]) == (loc, error_type)


def test_every_policy_id_has_text() -> None:
    assert set(POLICY_RULES) == set(POLICY_IDS)
    assert "$75/day" in POLICY_RULES["POL-2.3"]


@pytest.mark.parametrize(
    "changes",
    [
        {"route": "manager_review"},
        {"route": "finance_review", "human_decisions": [MANAGER_YES]},
    ],
    ids=["manager pending", "finance pending"],
)
def test_no_draft_while_pending(
    small: dict[str, Any], changes: dict[str, Any]
) -> None:
    with pytest.raises(ValueError, match="still waiting"):
        notification_node(small | changes)


def test_automatic_route_has_nop_deciding_human(small: dict[str:Any]) -> None:
    state = small | {"route": "auto_approve"}
    assert deciding_human(state) is None
    assert final_decision(state) == "approve"


@pytest.mark.parametrize(
    ("changes", "expected_refs"),
    [
        ({"route": "auto_approve"}, []),
        (
            {
                "route": "auto_deny",
                "violations": [OVER_CAP],
                "primary_decision": DENY_AI,
            },
            ["POL-2.3"],
        ),
        ({"route": "manager_review", "human_decisions": [MANAGER_NO]}, ["POL-3.2"]),
        (
            {
                "route": "manager_review",
                "human_decisions": [MANAGER_NO],
                "primary_decision": DENY_AI,
            },
            ["POL-3.2"],
        ),
        (FINANCE_OVERRULES, ["POL-2.4", "POL-2.3"]),
    ],
    ids=[
        "auto approve",
        "auto deny cites the broken rule",
        "human denies, AI approved",
        "human denies,AI cited other sections",
        "finance overrules manager",
    ],
)
def test_draft_states_outcome_and_reasons(
    small: dict[str, Any], changes: dict[str, Any], expected_refs: list[str]
) -> None:
    draft = notification_node(small | changes)["notification_draft"]
    outcome = "denied" if expected_refs else "approved"
    assert draft.count(f"was {outcome}.") == 1
    cited = re.findall(r"^- (POL-\d+\.\d+)", draft, re.MULTILINE)
    assert cited == expected_refs


def test_draft_keeps_internal_details_out(small: dict[str, Any]) -> None:
    draft = notification_node(small | FINANCE_OVERRULES)["notification_draft"]
    internal = [
        "confidence",
        "POL-5",
        "gpt-test",
        "M. Lee",
        "F. Cruz",
        "over budget",
    ]
    assert [word for word in internal if word in draft] == []


def test_answer_as_builds_a_valid_resume() -> None:
    command = answer_as("m. Lee", "deny", "POL-2.3", note="personal trip")
    answer = HumanAnswer.model_validate(command.resume)
    assert answer.policy_refs == ["POL-2.3"]
    assert answer.note == "personal trip"
