"""Tests for expense_agent.features (the 04 "no amount" set).

Expected values come from notebook 04 cells 1a-1c on the seed-42 data.
"""

import pandas as pd
import pytest

from expense_agent.data import load_claims
from expense_agent.features import NO_AMOUNT_FEATURES, build_features
from expense_agent.paths import GENERATED_DIR

COLUMNS = ["claim_id", "employee_id", "expense_date", "submitted_date"]


def make_batch(rows: list[tuple[str, str, str, str]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=COLUMNS)


def test_columns_match_04_order():
    batch = make_batch([("C1", "E1", "2026-03-02", "2026-03-05")])
    expected = ["days_to_submit", "is_weekend", "claims_in_month"]
    assert NO_AMOUNT_FEATURES == expected
    assert list(build_features(batch).columns) == expected


def test_days_to_submit():
    batch = make_batch([("C1", "E1", "2026-03-02", "2026-03-05")])
    assert build_features(batch).loc[0, "days_to_submit"] == 3


def test_weekend_is_saturday_and_sunday():
    batch = make_batch(
        [
            ("C1", "E1", "2026-03-06", "2026-03-10"),  # Friday
            ("C2", "E1", "2026-03-07", "2026-03-10"),  # Saturday
            ("C3", "E1", "2026-03-08", "2026-03-10"),  # Sunday
            ("C4", "E1", "2026-03-09", "2026-03-10"),  # Monday
        ]
    )
    assert build_features(batch)["is_weekend"].tolist() == [0, 1, 1, 0]


def test_claims_in_month_counts_per_employee_and_month():
    batch = make_batch(
        [
            ("C1", "E1", "2026-03-02", "2026-03-05"),
            ("C2", "E1", "2026-03-31", "2026-04-02"),
            ("C3", "E1", "2026-04-01", "2026-04-02"),
            ("C4", "E2", "2026-03-15", "2026-03-20"),
        ]
    )
    assert build_features(batch)["claims_in_month"].tolist() == [2, 2, 1, 1]


def test_keeps_the_input_index():
    batch = make_batch(
        [
            ("C1", "E1", "2026-03-02", "2026-03-05"),
            ("C2", "E2", "2026-03-02", "2026-03-05"),
        ]
    )
    batch.index = [10, 20]
    assert build_features(batch).index.tolist() == [10, 20]


def test_submitted_before_expense_is_refused():
    batch = make_batch([("C1", "E1", "2026-03-05", "2026-03-02")])
    with pytest.raises(ValueError, match="submitted before"):
        build_features(batch)


def test_real_claims_match_notebook_04():
    features = build_features(load_claims(GENERATED_DIR))
    assert len(features) == 330
    assert features["is_weekend"].sum() == 157
    assert features["days_to_submit"].sum() == 6090
    assert features["days_to_submit"].max() == 120
    assert features["claims_in_month"].max() == 17
    assert features.notna().all().all()
