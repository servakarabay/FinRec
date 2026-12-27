"""EVAL01 - Tie-aware ranking metrics (FinRec V4 evaluation, reused) plus MRR and bootstrap limits.

The FinRec catalog has three items, so K is limited to 3. A request for K = 10 raises an error:
on three items Recall@10 is always 1 and NDCG@10 is only NDCG@3 under another name."""
import numpy as np
import pandas as pd

from common import S, SEED, load_predictions, read_registry, save_csv, start_run
from finrec import evaluation as E

K = 3
SCENARIO = {"B": "B: history only (ratings up to FY2023)", "A": "A: same-year ratios (also define the label)"}


def check_cutoff(k, n_items=len(S)):
    if k > n_items:
        raise ValueError(f"K={k} is not valid for a catalog of {n_items} items")


def per_profile(Y, P, k=K) -> dict:
    """Metrics per fully labelled profile; ties are averaged over all consistent orders."""
    check_cutoff(k)
    full = np.isfinite(Y).all(1)
    Y, P = Y[full], np.where(np.isfinite(P[full]), P[full], 3.0).round(6)
    out = E.ranking_per_profile(Y, P)
    y, p = Y[:, E.PERMS], P[:, E.PERMS]
    w = (np.diff(p, axis=2) <= 0).all(2).astype(float)
    w /= w.sum(1, keepdims=True)
    rel = y >= E.RELEVANT
    rr = np.where(rel.any(2), 1 / (rel.argmax(2) + 1.0), 0.0)
    out["MRR@3"] = np.where((Y >= E.RELEVANT).any(1), (rr * w).sum(1), np.nan)
    return out


def bootstrap_ci(x, n_boot=2000, seed=SEED):
    """95% percentile interval over test profiles (one profile per company in FY2025)."""
    x = x[np.isfinite(x)]
    m = x[np.random.default_rng(seed).integers(0, len(x), (n_boot, len(x)))].mean(1)
    return np.percentile(m, [2.5, 97.5])


def score_run(run, s, P, is_rating=False):
    """Fill a registry row with validation and test metrics of a complete score matrix."""
    v, t = per_profile(s.Y[s.val], P[s.val]), per_profile(s.Y[s.test], P[s.test])
    lo, hi = bootstrap_ci(t["NDCG@3"])
    run.update(k=K, val_ndcg=round(float(v["NDCG@3"].mean()), 6), test_ndcg=round(float(t["NDCG@3"].mean()), 6),
               test_ndcg_ci95_low=round(float(lo), 6), test_ndcg_ci95_high=round(float(hi), 6),
               test_recall_at_1=round(float(np.nanmean(t["Recall@1"])), 6),
               test_mrr=round(float(np.nanmean(t["MRR@3"])), 6))
    more = {"test_NDCG@1": t["NDCG@1"].mean(), "test_top1_accuracy": t["Top1_accuracy"].mean(),
            "test_profiles_ranked": len(t["NDCG@3"])}
    if is_rating:
        more["test_MAE"] = E.rating_metrics(s.Y[s.test], P[s.test])["MAE"]
    run["other_metrics"] = {k: round(float(x), 6) for k, x in more.items()} | run.get("other_metrics", {})


def main():
    """One comparison table of every scored run in the registry, checked against its saved scores."""
    from DATA02_temporal_split import load_setup, with_fallback
    s = load_setup()
    with start_run("EVAL01", __file__, "Metric table and re-check of saved scores") as run:
        rows = []
        for r in read_registry():
            if r["status"] != "executed" or not r["test_ndcg"] or not r["output_path"].startswith("04_Results/predictions/"):
                continue
            P = with_fallback(s, load_predictions(s, r["output_path"].split("/")[-1][:-4]))
            again = per_profile(s.Y[s.test], P[s.test])["NDCG@3"].mean()
            if abs(again - float(r["test_ndcg"])) > 1e-4:
                raise AssertionError(f"{r['run_id']}: saved scores give {again}, registry has {r['test_ndcg']}")
            rows.append({k: r[k] for k in ("experiment_id", "run_id", "model", "scenario", "k", "val_ndcg", "test_ndcg",
                                           "test_ndcg_ci95_low", "test_ndcg_ci95_high", "test_recall_at_1", "test_mrr")})
        run["other_metrics"] = {"runs_rechecked": len(rows)}
        run["output_path"] = save_csv(pd.DataFrame(rows).sort_values(["scenario", "test_ndcg"], ascending=[False, False]),
                                      "EVAL01_model_comparison_at3.csv")


if __name__ == "__main__":
    main()
