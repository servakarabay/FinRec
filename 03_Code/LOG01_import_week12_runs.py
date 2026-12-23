"""LOG01 - Copy the Week 12 runs R001-R041 into MLflow and export the Run ID map.

The rows are copied from run_registry.csv with their original values and times and tagged imported = yes. Nothing is
re-run here. Runs from R042 on are logged to MLflow by common.start_run() while they execute."""
import pandas as pd

import common


def main():
    m = common._mlflow()
    have = set(m.search_runs(experiment_names=["FinRec"], max_results=5000).get("tags.run_id", pd.Series(dtype=str)).dropna())
    n = 0
    for r in common.read_registry():
        if r["status"] == "executed" and r["run_id"] not in have:
            common.log_mlflow(r, {"imported": "yes", "note_import": "logged to MLflow later from run_registry.csv"})
            n += 1
    d = m.search_runs(experiment_names=["FinRec"], max_results=5000)
    d = d[["tags.run_id", "run_id", "tags.experiment_id", "tags.model", "tags.started_utc", "metrics.val_ndcg", "metrics.test_ndcg"] + [c for c in ("tags.imported",) if c in d]]
    d.columns = ["run_id", "mlflow_run_uuid", "experiment_id", "model", "started_utc", "val_ndcg", "test_ndcg", "imported"][:d.shape[1]]
    d.sort_values("run_id").to_csv(common.OUT / "05_Run_Registry" / "mlflow_run_map.csv", index=False)
    print("imported", n, "runs; total in MLflow", len(d))


if __name__ == "__main__":
    main()
