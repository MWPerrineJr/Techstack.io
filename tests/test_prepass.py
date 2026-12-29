import mlflow
import numpy as np
import pandas as pd
import pytest

from expense_agent.data import load_claims
from expense_agent.models import Claim
from expense_agent.paths import GENERATED_DIR
from expense_agent.policy import Policy
from expense_agent.prepass import (
    CROSS_CLAIM_CODES,
    FINDING_KEYS,
    THRESHOLD_METRIC,
    TRACKING_URI,
    anomaly_scores,
    batch_prepass,
    batch_rule_findings,
    check_tracking_uri,
    fixed_threshold,
    start_states,
    stored_threshold,
)
from expense_agent.rules import rule_decision, run_rules


class FixedScorer:
    """Stub model: returns the scores we choose, in sklearn's sign."""

    def __init__(self, scores: list[float]) -> None:
        self.scores = np.asarray(scores, dtype=float)

    def score_samples(self, features: pd.DataFrame) -> np.ndarray:
        assert len(features) == len(self.scores)
        return -self.scores  # sklearn: lower = more unusual


@pytest.fixture(name="claims_df", scope="module")
def claims_df_fixture() -> pd.DataFrame:
    return load_claims(GENERATED_DIR)


def test_tracking_uri_is_absolute() -> None:
    assert TRACKING_URI.startswith("sqlite:////")
    assert TRACKING_URI.endswith("/mlflow.db")


def test_batch_findings_reproduce_run_rules(
    claims: list[Claim], policy: Policy
) -> None:
    findings = batch_rule_findings(claims, policy)
    expected = run_rules(claims, policy).set_index("claim_id")["rule_decision"]
    got = {
        claim_id: rule_decision(
            [v.code for v in keys["violations"]], [f.code for f in keys["flags"]]
        )
        for claim_id, keys in findings.items()
    }
    assert got == expected.to_dict()


def test_batch_findings_include_cross_claim(
    claims: list[Claim], policy: Policy
) -> None:
    findings = batch_rule_findings(claims, policy)
    codes = {v.code for keys in findings.values() for v in keys["violations"]}
    assert CROSS_CLAIM_CODES <= codes


def test_every_claim_gets_all_keys(claims: list[Claim], policy: Policy) -> None:
    findings = batch_rule_findings(claims, policy)
    assert set(findings) == {claim.claim_id for claim in claims}
    assert all(set(keys) == set(FINDING_KEYS) for keys in findings.values())


def test_fixed_threshold_counts_approved_only() -> None:
    scored = pd.DataFrame(
        {
            "anomaly_score": [0.95, 0.9, 0.8, 0.7, 0.1],
            "rule_decision": ["deny", "approve", "approve", "approve", "approve"],
        }
    )
    assert fixed_threshold(scored, budget=2) == 0.8


def test_anomaly_scores_flip_sign_keep_index(claims_df: pd.DataFrame) -> None:
    sample = claims_df.head(3)
    scores = anomaly_scores(FixedScorer([0.2, 0.9, 0.5]), sample)
    assert list(scores) == [0.2, 0.9, 0.5]
    assert scores.index.equals(sample.index)


def test_batch_prepass_flags_score_equal_to_threshold(
    claims_df: pd.DataFrame,
) -> None:
    sample = claims_df.head(3)
    result = batch_prepass(sample, FixedScorer([0.4, 0.5, 0.6]), threshold=0.5)
    flagged = [
        result[claim_id]["anomaly_flagged"] for claim_id in sample["claim_id"]
    ]
    assert flagged == [False, True, True]


def test_start_states_hold_claim_and_batch_keys(
    claims_df: pd.DataFrame, policy: Policy
) -> None:
    sample = claims_df.head(4)
    states = start_states(sample, policy, FixedScorer([0.1] * 4), threshold=0.5)
    expected_keys = {"claim", "anomaly_score", "anomaly_flagged", *FINDING_KEYS}
    assert list(states) == list(sample["claim_id"])
    for claim_id, state in states.items():
        assert set(state) == expected_keys
        assert isinstance(state["claim"], Claim)
        assert state["claim"].claim_id == claim_id


def test_start_states_refuse_repeated_claim_id(
    claims_df: pd.DataFrame, policy: Policy
) -> None:
    sample = pd.concat([claims_df.head(2), claims_df.head(1)])
    with pytest.raises(ValueError, match="repeated"):
        start_states(sample, policy, FixedScorer([0.1] * 3), threshold=0.5)


def test_stored_threshold_reads_metric() -> None:
    run = pd.Series({f"metrics.{THRESHOLD_METRIC}": 0.5789})
    assert stored_threshold(run) == pytest.approx(0.5789)


def test_stored_threshold_missing_raises() -> None:
    with pytest.raises(LookupError, match="9a"):
        stored_threshold(pd.Series({"run_id": "abc"}))


def test_check_tracking_uri_refuses_another_store(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(mlflow, "get_tracking_uri", lambda: "sqlite:///mlflow.db")
    with pytest.raises(RuntimeError, match="expected"):
        check_tracking_uri()


def test_start_states_add_the_stay_to_covered_meals(
    claims_df: pd.DataFrame, policy: Policy
) -> None:
    scorer = FixedScorer([0.0] * len(claims_df))
    states = start_states(claims_df, policy, scorer, threshold=0.5)
    with_stay = [state for state in states.values() if "overnight_stay" in state]
    assert len(with_stay) == 31  # generated data, seed 42
    assert {state["claim"].category for state in with_stay} == {"Meals"}
