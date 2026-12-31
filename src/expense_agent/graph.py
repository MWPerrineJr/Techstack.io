"""The Review graph: model nodes and the wiring between every node.

This is the only module that knows models exist (05 cells 4a, 5a, 5b
and 9c). It never creates a client: the caller passes them in as
``ReviewModels``, so tests run the whole graph on free stubs.

Imports go one way: review <- routing <- human <- graph.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from jevals import Noul
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from expense_agent.human import finance_node, manager_node, notification_node
from expense_agent.models import Claim, Flag, Hint, Violation
from expense_agent.paths import POLICY_PATH
from expense_agent.policy import load_policy
from expense_agent.review import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    ReviewState,
    build_review_message,
    compare_decisions,
    stored_decision,
)
from expense_agent.routing import next_step, router_node
from expense_agent.rules import (
    HINT_RULES,
    apply_rules,
    collect_findings,
    is_own_vehicle,
)

POLICY = load_policy(POLICY_PATH)
TYPED_CHECKS_VERSION = "typed-v3"  # change it whenever a question changes
TYPED_FIELDS = {"category", "merchant", "business_purpose"}

VAGUE_PURPOSE = Noul(
    "Does claim.business_purpose leave unclear why this claim.category "
    "purchase at claim.merchant was needed?",
    criteria={
        "true": (
            "It gives no reason at all, only a filler word such as "
            "'business', 'meeting', or 'misc'"
        ),
        "false": (
            "It says why the purchase was needed, even briefly: what the "
            "item is used for, or which client, event or trip it served"
        ),
    },
)
CATEGORY_MISMATCH = Noul(
    "Is claim.merchant the wrong kind of business for claim.category?",
    criteria={
        "true": "The merchant would not normally sell what the category covers",
        "false": "The merchant could plausibly sell it, or is not known",
    },
)

type Node = Callable[[ReviewState], dict[str, Any]]


class StructuredReviewer(Protocol):
    """What ``with_structured_output(..., include_raw=True)`` returns."""

    def invoke(self, messages: list[tuple[str, str]], /) -> dict[str, Any]:
        """Return a dict with ``raw``, ``parsed`` and ``parsing_error``."""
        ...


class TypedChecker(Protocol):
    """Anything with a jevals backend's ``run_sync``."""

    def run_sync(self, state: Any, questions: dict[str, Any]) -> Any:
        """Return a response with ``answers`` and ``raw``."""
        ...


@dataclass(frozen=True)
class ReviewModels:
    """The three clients the graph calls, and the names stored with answers."""

    primary: StructuredReviewer
    primary_name: str
    checker: StructuredReviewer
    checker_name: str
    typed: TypedChecker


def rules_node(state: ReviewState) -> dict[str, Any]:
    """Run the deterministic rules on the claim before any model.

    In a batch, ``prepass.start_states`` has already run every rule on
    the whole upload (duplicates and splits need other claims), so skip.
    """
    if "violations" in state:
        return {}
    claims = [state["claim"]]
    violations, flags = collect_findings(claims, POLICY)
    hints = apply_rules(claims, HINT_RULES, POLICY)
    return {"violations": violations, "flags": flags, "hints": hints}


def ask_reviewer(
    reviewer: StructuredReviewer, model_name: str, state: ReviewState
) -> dict[str, Any]:
    """Send one claim to a reviewer; return the decision to store (POL-6).

    Both reviewers go through here, so the checker gets exactly the
    primary's prompt and message and never sees its answer (POL-5.6).
    """
    messages = [("system", SYSTEM_PROMPT), ("human", build_review_message(state))]
    meta = {"prompt_version": PROMPT_VERSION, "model": model_name}
    return stored_decision(reviewer.invoke(messages), meta)


def make_primary_node(reviewer: StructuredReviewer, model_name: str) -> Node:
    """Build the node that asks the primary model for a decision (POL-4)."""

    def primary_node(state: ReviewState) -> dict[str, Any]:
        return {"primary_decision": ask_reviewer(reviewer, model_name, state)}

    return primary_node


def make_checker_node(reviewer: StructuredReviewer, model_name: str) -> Node:
    """Build the node that gets a blind second decision (POL-5.6).

    A claim already bound for a human is skipped: it costs nothing.
    """

    def checker_node(state: ReviewState) -> dict[str, Any]:
        primary = state["primary_decision"]
        if primary.get("parse_failed") or primary["decision"] == "review":
            return {"checker_verdict": {"skipped": True}}
        verdict = ask_reviewer(reviewer, model_name, state)
        if verdict.get("parse_failed"):
            return {"checker_verdict": verdict | {"agrees": False}}
        return {"checker_verdict": verdict | compare_decisions(primary, verdict)}

    return checker_node


def build_typed_questions(claim: Claim) -> dict[str, Noul]:
    """Return the questions that apply to this claim (POL-5.3, POL-5.4).

    A missing purpose is already flagged by the rules, so it is not asked.
    The employee's own car is not a vendor, so a mismatch is not asked.
    """
    questions = {}
    if not is_own_vehicle(claim, POLICY):
        questions["category_mismatch"] = CATEGORY_MISMATCH
    if claim.business_purpose is not None:
        questions["vague_purpose"] = VAGUE_PURPOSE
    return questions


def make_typed_checks_node(checker: TypedChecker) -> Node:
    """Build the node that stores Jev's score for each question (POL-5).

    The description is left out: it must not stand in for a vague purpose.
    """

    def typed_checks_node(state: ReviewState) -> dict[str, Any]:
        claim = state["claim"]
        questions = build_typed_questions(claim)
        if not questions:  # own vehicle and no purpose: nothing to ask
            return {
                "typed_checks": {
                    "scores": {},
                    "model": None,
                    "version": TYPED_CHECKS_VERSION,
                }
            }
        payload = {"claim": claim.model_dump(include=TYPED_FIELDS)}
        response = checker.run_sync(payload, questions)
        scores = {name: response.answers[name].probability for name in questions}
        return {
            "typed_checks": {
                "scores": scores,
                "model": response.raw.get("model"),
                "version": TYPED_CHECKS_VERSION,
            }
        }

    return typed_checks_node


def claim_serializer() -> JsonPlusSerializer:
    """Return the serializer every checkpointer for this graph must use.

    A checkpoint may only rebuild classes listed here.
    """
    return JsonPlusSerializer(allowed_msgpack_modules=[Claim, Violation, Flag, Hint])


def build_graph(
    models: ReviewModels, checkpointer: BaseCheckpointSaver | None = None
) -> CompiledStateGraph:
    """Wire every node into the review graph (POL-4 to POL-6).

    A paused claim lives in the checkpointer. The default keeps it in
    memory, so it is lost when the process ends; the app passes a
    database one.
    """
    if checkpointer is None:
        checkpointer = InMemorySaver(serde=claim_serializer())

    graph = StateGraph(ReviewState)
    graph.add_node("rules", rules_node)
    graph.add_node("primary", make_primary_node(models.primary, models.primary_name))
    graph.add_node("checker", make_checker_node(models.checker, models.checker_name))
    graph.add_node("typed_checks", make_typed_checks_node(models.typed))
    graph.add_node("router", router_node)
    graph.add_node("manager", manager_node)
    graph.add_node("finance", finance_node)
    graph.add_node("notification", notification_node)

    graph.add_edge(START, "rules")
    graph.add_edge("rules", "primary")
    graph.add_edge("primary", "checker")
    graph.add_edge("checker", "typed_checks")
    graph.add_edge("typed_checks", "router")
    graph.add_conditional_edges(
        "router",
        next_step,
        {
            "auto_approve": "notification",
            "auto_deny": "notification",
            "manager_review": "manager",
        },
    )
    graph.add_conditional_edges(
        "manager",
        next_step,
        {"manager_review": "notification", "finance_review": "finance"},
    )
    graph.add_edge("finance", "notification")
    graph.add_edge("notification", END)
    return graph.compile(checkpointer=checkpointer)
