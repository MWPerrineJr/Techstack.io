"""Soft-delete duplicate 04_anomaly_model runs; keep the newest per candidate.

Dry run by default; pass --apply to delete. Deleted runs can be restored with
MlflowClient().restore_run(run_id) until `mlflow gc` purges them.
"""

import argparse
from pathlib import Path

import mlflow
from mlflow.tracking import MlflowClient

ROOT = Path(__file__).resolve().parent.parent  # scripts/ -> project root
TRACKING_URI = f"sqlite:///{ROOT / 'mlflow.db'}"
EXPERIMENT_NAME = "04_anomaly_model"
DATA_VERSION = "2026-11-27 weekend-trip fix"
CANDIDATES = ["baseline (all 7)", "no amount"]
EXPECTED_DUPLICATES = 8  # 5 runs per candidate, keep 1 each
METRIC = "metrics.all/precision"
SHOW = ["run_id", "params.feature_set", "start_time", METRIC]


def candidate_runs():
    """Activate candidate runs for this data version, newest first."""
    runs = mlflow.search_runs(
        experiment_names=[EXPERIMENT_NAME],
        filter_string=f"tags.data_version = '{DATA_VERSION}'",
        order_by=["attributes.start_time DESC"],
    )
    return runs[runs["params.feature_set"].isin(CANDIDATES)]


def main() -> None:
    """Find duplicates, check they are true copies, delete only with --apply."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="delete the runs")
    args = parser.parse_args()

    assert (ROOT / "pyproject.toml").exists(), f"not the project root: {ROOT}"
    assert TRACKING_URI.startswith("sqlite:////"), "relative sqlite path"
    mlflow.set_tracking_uri(TRACKING_URI)

    runs = candidate_runs()
    keep = runs.drop_duplicates("params.feature_set")  # newest per candidate
    drop = runs[~runs["run_id"].isin(keep["run_id"])]

    # Safety checks before touching anything
    assert set(keep["params.feature_set"]) == set(CANDIDATES), "missing candidate"
    assert len(drop) == EXPECTED_DUPLICATES, (
        f"expected {EXPECTED_DUPLICATES} duplicates, found {len(drop)}"
    )
    copies = runs.groupby("params.feature_set")[METRIC].nunique()
    assert copies.eq(1).all(), f"runs differ, not duplicates:\n{copies}"

    print("Keep:")
    print(keep[SHOW].to_string(index=False))
    print("\nDELETE:")
    print(drop[SHOW].to_string(index=False))

    if not args.apply:
        print("\ndry run: nothing deleted (re-run with --apply)")
        return

    client = MlflowClient()
    for run_id in drop["run_id"]:
        client.delete_run(run_id)  # soft delete: lifecycle_stage = deleted

    remaining = candidate_runs()  # search_runs returns active runs only
    assert set(remaining["run_id"]) == set(keep["run_id"]), "cleanup mismatch"
    print(f"\ndeleted {len(drop)} runs; {len(remaining)} remain")


if __name__ == "__main__":
    main()
