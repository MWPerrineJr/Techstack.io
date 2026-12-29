"""Batch pre-pass: what must run once per upload, before the graph.

Two signals cannot come from one claim alone (05 cells 9a-9b):

- Cross-claim rules: duplicates (POL-1.4) and split purchases (POL-1.5)
  compare claims with each other.
- The anomaly score (POL-5.7): its ``claims_in_month`` feature counts
  within the upload.

``start_states`` runs both and returns one ready-to-involve graph state
per claim. The anomaly threshold is read from the 04 MLflow run, where
05 cell 9a logged it once; it is never recomputed per upload.
"""

from typing import Any, Protocol

import mlflow
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from expense_agent.features import NO_AMOUNT_FEATURES, build_features
from expense_agent.models import Claim, Finding, to_claims
from expense_agent.paths import PROJECT_ROOT
from expense_agent.policy import Policy
from expense_agent.rules import HINT_RULES, apply_rules, collect_findings
from expense_agent.trips import overnight_stays

TRACKING_URI = f"sqlite:///{PROJECT_ROOT / 'mlflow.db'}"
EXPERIMENT_04 = "04_anomaly_model"
DATA_VERSION_04 = "2026-11-27 weekend-trip fix"
ANOMALY_FEATURE_SET = "no amount"
ANOMALY_BUDGET = 10  # flags among the 237 rule-approved reference claims
THRESHOLD_METRIC = f"approved/threshold_at_{ANOMALY_BUDGET}"
FINDING_KEYS = ("violations", "flags", "hints")
CROSS_CLAIM_CODES = frozenset({"duplicate", "split_transaction"})

type FindingLists = dict[str, list[Finding]]


class AnomalyScorer(Protocol):
    """Anything with IsolationForest's ``score_samples``; tests pass a stub."""

    def score_samples(self, features: pd.DataFrame) -> np.ndarray:
        """Return one score per row; lower = more unusual (sklearn)."""
        ...


def batch_rule_findings(
    claims: list[Claim], policy: Policy
) -> dict[str, FindingLists]:
    """Run every rule once on the whole upload; group findings by claim.

    Every claim gets all three keys, empty lists included, so a graph
    node can tell "checked, nothing found" from "not checked".
    """
    violations, flags = collect_findings(claims, policy)
    hints = apply_rules(claims, HINT_RULES, policy)
    findings: dict[str, FindingLists] = {
        claim.claim_id: {key: [] for key in FINDING_KEYS} for claim in claims
    }
    for key, items in zip(FINDING_KEYS, (violations, flags, hints), strict=True):
        for item in items:
            findings[item.claim_id][key].append(item)
    return findings


def check_tracking_uri() -> None:
    """Refuse to touch MLflow unless the caller set the project store.

    Raises:
        RuntimeError: if the current tracking URI is not ``TRACKING_URI``
            (12-08: a relative sqlite path silently opens a second,
            empty database).
    """
    current = mlflow.get_tracking_uri()
    if current != TRACKING_URI:
        raise RuntimeError(f"tracking URI is {current!r}, expected {TRACKING_URI!r}")


def find_anomaly_run() -> pd.Series:
    """Return the one active 04 run that logged the "no amount" model.

    Raises:
        LookupError: if no run, or more than one, matches.
    """
    check_tracking_uri()
    runs = mlflow.search_runs(
        experiment_names=[EXPERIMENT_04],
        filter_string=(
            f"tags.data_version = '{DATA_VERSION_04}' "
            f"AND params.feature_set = '{ANOMALY_FEATURE_SET}'"
        ),
    )
    if len(runs) != 1:
        raise LookupError(f"expected one 04 run, found {len(runs)}")
    return runs.iloc[0]


def load_anomaly_model(run: pd.Series) -> IsolationForest:
    """Load the model the 04run logged, by its LoggedModel URI (MLflow 3).

    Raises:
        LookupError: if the run logged no model, or more than one.
        ValueError: if the model expects other features than
            ``NO_AMOUNT_FEATURES`` (train/serve skew).
    """
    check_tracking_uri()
    models = mlflow.search_logged_models(
        experiment_ids=[run["experiment_id"]],
        filter_string=f"source_run_id = '{run['run_id']}'",
        output_format="list",
    )
    if len(models) != 1:
        raise LookupError(f"expected one logged model, found {len(models)}")
    model = mlflow.sklearn.load_model(models[0].model_uri)
    if list(model.feature_names_in_) != NO_AMOUNT_FEATURES:
        raise ValueError(f"model features {list(model.feature_names_in_)}")
    return model


def stored_threshold(run: pd.Series) -> float:
    """Read the fixed POL-5.7 threshold that 05 cell 9a logged on the run.

    Raises:
        LookupError: if the metric was never logged (run05 cell 9a once).
    """
    value = run.get(f"metrics.{THRESHOLD_METRIC}")
    if pd.isna(value):
        raise LookupError(f"{THRESHOLD_METRIC} not logged: run 05 cell 9a once")
    return float(value)


def anomaly_scores(model: AnomalyScorer, claims_df: pd.DataFrame) -> pd.Series:
    """Score claims; higher = more unusual (04 negates score_samples)."""
    scores = -model.score_samples(build_features(claims_df))
    return pd.Series(scores, index=claims_df.index, name="anomaly_score")


def fixed_threshold(scored: pd.DataFrame, budget: int) -> float:
    """Score of the budget-th most unusual rule-approved claim (12-18 rule)."""
    approved = scored.loc[scored["rule_decision"] == "approve", "anomaly_score"]
    return float(approved.sort_values(ascending=False).iloc[budget - 1])


def batch_prepass(
    claims_df: pd.DataFrame, model: AnomalyScorer, threshold: float
) -> dict[str, dict[str, Any]]:
    """Score one upload; map each claim_id to its anomaly state keys."""
    scores = anomaly_scores(model, claims_df)
    return {
        claim_id: {
            "anomaly_score": float(score),
            "anomaly_flagged": bool(score >= threshold),
        }
        for claim_id, score in zip(claims_df["claim_id"], scores, strict=True)
    }


def start_states(
    claims_df: pd.DataFrame,
    policy: Policy,
    model: AnomalyScorer,
    threshold: float,
) -> dict[str, dict[str, Any]]:
    """Build one start state per claim: the claim plus every batch result.

    Raises:
        ValueError: if a claim_id appears twice (states are keyed by it).
    """
    duplicated = claims_df["claim_id"].duplicated()
    if duplicated.any():
        repeats = sorted(claims_df.loc[duplicated, "claim_id"].unique())
        raise ValueError(f"claim_id must be unique; repeated: {repeats}")
    claims = to_claims(claims_df)
    findings = batch_rule_findings(claims, policy)
    anomaly = batch_prepass(claims_df, model, threshold)
    states = {
        claim.claim_id: {
            "claim": claim,
            **anomaly[claim.claim_id],
            **findings[claim.claim_id],
        }
        for claim in claims
    }
    for claim_id, stay in overnight_stays(claims).items():
        states[claim_id]["overnight_stay"] = stay
    return states
