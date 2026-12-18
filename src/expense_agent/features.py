"""Claim features for the anomaly model (notebook 04, "no amount" set).

Only ``claims_in_month`` depends on other claims: it counts within the
batch passed in, so call ``build_features`` once per upload. In the app
it will count from the database instead (app stage).
"""

import pandas as pd

NO_AMOUNT_FEATURES = ["days_to_submit", "is_weekend", "claims_in_month"]
WEEKEND_START = 5  # day_of_week: Monday = 0, so 5-6 are Saturday-Sunday


def build_features(claims_df: pd.DataFrame) -> pd.DataFrame:
    """Build the "no amount" features for one upload (POL-5.7 input).

    Args:
        claims_df: One batch of claims; dates may be strings or datetimes.

    Returns:
        One row per claim, columns ``NO_AMOUNT_FEATURES`` in 04 order,
        same index as ``claims_df``.

    Raises:
        ValueError: if a claim was submitted before its expense date.
    """
    expense_date = pd.to_datetime(claims_df["expense_date"])
    submitted_date = pd.to_datetime(claims_df["submitted_date"])
    expense_month = expense_date.dt.to_period("M")

    features = pd.DataFrame(index=claims_df.index)
    features["days_to_submit"] = (submitted_date - expense_date).dt.days
    is_weekend = expense_date.dt.day_of_week >= WEEKEND_START
    features["is_weekend"] = is_weekend.astype(int)
    features["claims_in_month"] = (
        claims_df["claim_id"]
        .groupby([claims_df["employee_id"], expense_month])
        .transform("count")
    )

    if features["days_to_submit"].lt(0).any():
        raise ValueError("a claim was submitted before its expense date")
    return features[NO_AMOUNT_FEATURES]
