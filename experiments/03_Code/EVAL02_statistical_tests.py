"""EVAL02 - Paired bootstrap interval and paired sign-flip test on per-company NDCG@3."""
import numpy as np
import pandas as pd

from common import SEED, load_predictions, read_registry, save_csv, start_run
from DATA02_temporal_split import load_setup, with_fallback
from EVAL01_ranking_metrics import per_profile
from finrec import evaluation as E


def paired_test(Y, A, B, n_perm=10000, seed=SEED):
    d = per_profile(Y, A)["NDCG@3"] - per_profile(Y, B)["NDCG@3"]
    diff, lo, hi = E.paired_bootstrap(Y, A, B)
    sign = np.random.default_rng(seed).choice([-1.0, 1.0], (n_perm, len(d)))
    p = (1 + (np.abs((sign * d).mean(1)) >= abs(d.mean()) - 1e-12).sum()) / (n_perm + 1)
    return {"n": len(d), "difference": diff, "ci95_low": lo, "ci95_high": hi, "p_sign_flip": p}


def best_baseline() -> dict:
    """The baseline with the highest validation NDCG@3; the test set plays no role."""
    rows = [r for r in read_registry() if r["experiment_id"].startswith("BASE") and r["status"] == "executed"]
    return max(rows, key=lambda r: float(r["val_ndcg"]))


def main():
    s = load_setup()
    Y = s.Y[s.test]
    with start_run("EVAL02", __file__, "Paired tests against the best baseline",
                   {"n_boot": 2000, "n_perm": 10000}, seed=SEED) as run:
        base, latest = best_baseline(), {}
        for r in read_registry():
            if r["status"] == "executed" and r["output_path"].startswith("04_Results/predictions/"):
                latest[r["output_path"]] = r
        score = lambda r: with_fallback(s, load_predictions(s, r["output_path"].split("/")[-1][:-4]))[s.test]
        ref, rows = score(base), []
        for r in latest.values():
            if r["run_id"] != base["run_id"]:
                rows.append({"model": r["model"], "run_id": r["run_id"], "scenario": r["scenario"], "best_baseline": base["model"],
                             "baseline_run_id": base["run_id"], "same_information": r["scenario"][0] == "B",
                             "metric": "NDCG@3", **paired_test(Y, score(r), ref)})
        run["other_metrics"] = {"best_baseline_on_validation": base["model"], "baseline_run": base["run_id"]}
        run["output_path"] = save_csv(pd.DataFrame(rows), "EVAL02_paired_tests_at3.csv")


if __name__ == "__main__":
    main()
