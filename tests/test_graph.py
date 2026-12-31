import json
import re
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest
from langgraph.types import Command
from pydantic import ValidationError

from expense_agent.graph import (
    CATEGORY_MISMATCH,
    TYPED_FIELDS,
    VAGUE_PURPOSE,
    ReviewModels,
    build_graph,
    build_typed_questions,
    make_checker_node,
    make_primary_node,
    make_typed_checks_node,
    rules_node,
)
from expense_agent.human import answer_as
from expense_agent.models import Claim
from expense_agent.review import SYSTEM_PROMPT, CitedReviewDecision

APPROVE = {
    "decision": "approve",
    "rationale": "Within the policy.",
    "confidence": 0.95,
    "policy_refs": [],
}
DENY = APPROVE | {"decision": "deny", "policy_refs": ["POL-2.3"]}


class StubReviewer:
    """Returns one fixed answer and records the messages it was sent."""

    def __init__(self, answer: dict[str, Any] | None) -> None:
        self.answer = answer  # None = output that fails validation
        self.calls: list[list[tuple[str, str]]] = []

    def invoke(self, messages: list[tuple[str, str]], /) -> dict[str, Any]:
        self.calls.append(messages)
        if self.answer is None:
            raw = SimpleNamespace(text="{oops")
            return {"raw": raw, "parsed": None, "parsing_error": ValueError("bad")}
        parsed = CitedReviewDecision.model_validate(self.answer)
        return {"raw": None, "parsed": parsed, "parsing_error": None}


class StubJev:
    """Scores every question the same and records what it was sent."""

    def __init__(self, score: float = 0.05) -> None:
        self.score = score
        self.payloads: list[dict[str, Any]] = []

    def run_sync(self, state: Any, questions: dict[str, Any]) -> SimpleNamespace:
        self.payloads.append(state)
        answers = {n: SimpleNamespace(probability=self.score) for n in questions}
        return SimpleNamespace(answers=answers, raw={"model": "jev-stub"})


@pytest.fixture(name="meal")
def meal_fixture(make_claim: Callable[..., Claim]) -> Claim:
    return make_claim("Meals", amount=40.0, business_purpose="lunch with Acme")


def test_rules_node_runs_alone_but_keeps_batch_findings(meal: Claim) -> None:
    over_cap = meal.model_copy(update={"amount": 90.0})
    found = rules_node({"claim": over_cap})
    assert "over_cap" in [v.code for v in found["violations"]]
    assert set(found) == {"violations", "flags", "hints"}
    assert rules_node({"claim": over_cap, "violations": []}) == {}


def test_primary_node_stamps_prompt_and_model(meal: Claim) -> None:
    node = make_primary_node(StubReviewer(APPROVE), "gpt-stub")
    decision = node({"claim": meal})["primary_decision"]
    assert decision["decision"] == "approve"
    assert decision["model"] == "gpt-stub"
    assert decision["prompt_version"] == "review-v5"


def test_checker_is_blind_to_the_primary(meal: Claim) -> None:
    primary, checker = StubReviewer(DENY), StubReviewer(DENY)
    state = {"claim": meal}
    state |= make_primary_node(primary, "gpt-stub")(state)
    verdict = make_checker_node(checker, "claude-stub")(state)["checker_verdict"]
    assert checker.calls == primary.calls  # same prompt, same message
    system, human = checker.calls[0]
    assert system == ("system", SYSTEM_PROMPT)
    assert set(json.loads(human[1])) == {"claim", "violations", "flags", "hints"}
    assert verdict["agrees"] is True
    assert verdict["model"] == "claude-stub"


@pytest.mark.parametrize(
    "primary",
    [{"decision": "review"}, {"parse_failed": True}],
    ids=["undecided", "unreadable"],
)
def test_checker_skips_claims_bound_for_a_human(
    meal: Claim, primary: dict[str, Any]
) -> None:
    reviewer = StubReviewer(APPROVE)
    node = make_checker_node(reviewer, "claude-stub")
    update = node({"claim": meal, "primary_decision": primary})
    assert update == {"checker_verdict": {"skipped": True}}
    assert reviewer.calls == []  # not called, so not paid


def test_readable_checker_counts_as_disagreement(meal: Claim) -> None:
    node = make_checker_node(StubReviewer(None), "claude-stub")
    verdict = node({"claim": meal, "primary_decision": APPROVE})["checker_verdict"]
    assert verdict["parse_failed"] is True
    assert verdict["agrees"] is False


def test_typed_checks_send_only_three_fields(meal: Claim) -> None:
    jev = StubJev(score=0.9)
    checks = make_typed_checks_node(jev)({"claim": meal})["typed_checks"]
    assert set(jev.payloads[0]["claim"]) == {
        "category",
        "merchant",
        "business_purpose",
    }
    assert checks["scores"] == {"category_mismatch": 0.9, "vague_purpose": 0.9}
    assert checks["model"] == "jev-stub"
    assert checks["version"] == "typed-v3"


def test_questions_point_at_the_fields_they_are_sent() -> None:
    # typed-v2 said "claim, business_purpose": a typo no other test could see
    vague = set(re.findall(r"claim\.(\w+)", VAGUE_PURPOSE.instructions))
    mismatch = set(re.findall(r"claim\.(\w+)", CATEGORY_MISMATCH.instructions))
    assert vague == TYPED_FIELDS
    assert mismatch == {"category", "merchant"}


def test_missing_purpose_is_not_asked(meal: Claim) -> None:
    no_purpose = meal.model_copy(update={"business_purpose": None})
    assert set(build_typed_questions(no_purpose)) == {"category_mismatch"}


@pytest.mark.parametrize(
    ("merchant", "expected"),
    [
        ("Personal vehicle", {"vague_purpose"}),
        ("Best Buy", {"vague_purpose", "category_mismatch"}),
    ],
)
def test_own_vehicle_is_not_asked_about_mismatch(
    make_claim: Callable[..., Claim], merchant: str, expected: set[str]
) -> None:
    claim = make_claim("Mileage", merchant=merchant)
    assert set(build_typed_questions(claim)) == expected


def test_no_questions_means_no_jev_call(make_claim: Callable[..., Claim]) -> None:
    claim = make_claim("Mileage", business_purpose=None)
    jev = StubJev()
    checks = make_typed_checks_node(jev)({"claim": claim})["typed_checks"]
    assert checks["scores"] == {}
    assert jev.payloads == []  # not called, so nothing to fail on


CONFIG = {"configurable": {"thread_id": "test"}}
MANAGER_YES = answer_as("M. Lee", "approve")
MANAGER_NO = answer_as("M. Lee", "deny", "POL-2.3")
FINANCE_NO = answer_as("F. Cruz", "deny", "POL-2.3")


def stub_models(answer: dict[str, Any], jev_score: float = 0.05) -> ReviewModels:
    return ReviewModels(
        primary=StubReviewer(answer),
        primary_name="gpt-stub",
        checker=StubReviewer(answer),
        checker_name="claude-stub",
        typed=StubJev(jev_score),
    )


@pytest.mark.parametrize(
    ("amount", "ai", "jev_score", "answers", "route", "outcome"),
    [
        (40.0, APPROVE, 0.05, [], "auto_approve", "approved"),
        (90.0, DENY, 0.05, [], "auto_deny", "denied"),
        (40.0, APPROVE, 0.90, [MANAGER_YES], "manager_review", "approved"),
        (40.0, APPROVE, 0.90, [MANAGER_NO], "manager_review", "denied"),
        (
            1250.0,
            DENY,
            0.05,
            [MANAGER_YES, FINANCE_NO],
            "finance_review",
            "denied",
        ),
    ],
    ids=[
        "auto approve",
        "auto deny",
        "manager approves",
        "manager denies",
        "finance overrules",
    ],
)
def test_graph_reaches_every_route(
    meal: Claim,
    amount: float,
    ai: dict[str, Any],
    jev_score: float,
    answers: list[Command],
    route: str,
    outcome: str,
) -> None:
    graph = build_graph(stub_models(ai, jev_score))
    claim = meal.model_copy(update={"amount": amount})
    result = graph.invoke({"claim": claim}, CONFIG)
    for answer in answers:
        assert "__interrupt__" in result  # paused: waiting for a person
        assert "notification_draft" not in result
        result = graph.invoke(answer, CONFIG)
    assert "__interrupt__" not in result
    assert result["route"] == route
    assert len(result.get("human_decisions", [])) == len(answers)
    assert f"was {outcome}." in result["notification_draft"]


def test_finance_sees_the_manager_decision(meal: Claim) -> None:
    graph = build_graph(stub_models(DENY))
    claim = meal.model_copy(update={"amount": 1250.0})
    paused = graph.invoke({"claim": claim}, CONFIG)
    first = paused["__interrupt__"][0].value
    assert (first["tier"], first["human_decisions"]) == ("manager", [])
    paused = graph.invoke(MANAGER_YES, CONFIG)
    second = paused["__interrupt__"][0].value
    assert second["tier"] == "finance"
    assert [d["reviewer"] for d in second["human_decisions"]] == ["M. Lee"]


def test_bad_answer_keeps_the_claim_open(meal: Claim) -> None:
    graph = build_graph(stub_models(APPROVE, jev_score=0.90))
    graph.invoke({"claim": meal}, CONFIG)
    with pytest.raises(ValidationError, match="must cite"):
        graph.invoke(answer_as("M. Lee", "deny"), CONFIG)
    assert graph.get_state(CONFIG).next == ("manager",)
    result = graph.invoke(MANAGER_NO, CONFIG)
    assert len(result["human_decisions"]) == 1


def test_resume_never_pays_twice(meal: Claim) -> None:
    models = stub_models(DENY)
    graph = build_graph(models)
    claim = meal.model_copy(update={"amount": 1250.0})
    graph.invoke({"claim": claim}, CONFIG)
    graph.invoke(MANAGER_YES, CONFIG)
    graph.invoke(FINANCE_NO, CONFIG)
    assert len(models.primary.calls) == 1
    assert len(models.checker.calls) == 1
    assert len(models.typed.payloads) == 1
