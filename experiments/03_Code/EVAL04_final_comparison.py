"""EVAL04 - One table for every history-only model on the same 602 test firms (FY2025).

Best baseline = highest FY2024 NDCG@3 among BASE runs. Paired tests against it are Holm-corrected over all other models.
Models that read the ratios of the scored year (MAIN01, EXP02) stay out: the label is a rule of those ratios."""
import numpy as np
import pandas as pd

import common
from DATA02_temporal_split import load_setup, with_fallback
from EVAL01_ranking_metrics import SCENARIO, bootstrap_ci, per_profile
from EXP02B_main_model_ablations import holm
from EXP03D_comparison import paired
from EXP05_business_rule import first_share

NAMES = {"HW3 NMF": "NMF, HW3 settings", "HW3 SVD": "SVD, HW3 settings", "NMF, tuned": "NMF", "SVD, tuned": "SVD", "LightGCN, 1 layers": "LightGCN, 1 layer"}
WEEK12 = "NMF, HW3 settings"
SKIP = tuple(f"LightGCN, {L} layers" for L in (0, 2, 3, 4)) + ("Main model, mean history only",)


def history_models(s):
    """Model -> (run IDs, seeds, experiment, list of complete score matrices); the newest run of every seed is used."""
    out = {}
    for r in common.read_registry():
        if (r["status"] == "executed" and r["scenario"] == SCENARIO["B"] and r["model"] not in SKIP and r["experiment_id"].startswith(("BASE", "EXP01", "EXP03"))
                and r["output_path"].startswith("04_Results/predictions/")):
            out.setdefault(NAMES.get(r["model"], r["model"]), {})[r["seed"]] = r
    return {k: (" ".join(r["run_id"] for r in v.values()), len(v), next(iter(v.values()))["experiment_id"],
                [with_fallback(s, common.load_predictions(s, r["output_path"].split("/")[-1][:-4])) for r in v.values()]) for k, v in out.items()}


def main():
    s = load_setup()
    M, rows, per = history_models(s), [], {}
    for name, (ids, n, eid, Ps) in M.items():
        v = np.mean([per_profile(s.Y[s.val], P[s.val])["NDCG@3"].mean() for P in Ps])
        t = [per_profile(s.Y[s.test], P[s.test]) for P in Ps]
        per[name] = np.mean([x["NDCG@3"] for x in t], 0)
        lo, hi = bootstrap_ci(per[name])
        share = np.mean([first_share(P[s.test]) for P in Ps], 0)
        rows.append({"model": name, "experiment_id": eid, "run_ids": ids, "runs": n, "val_NDCG@3": v, "test_NDCG@3": per[name].mean(), "ci95_low": lo, "ci95_high": hi,
                     "test_Recall@1": np.mean([np.nanmean(x["Recall@1"]) for x in t]), "test_MRR@3": np.mean([np.nanmean(x["MRR@3"]) for x in t]),
                     "coverage_at_1": (share > 0).mean(), "first_advice_entropy": float(-(share[share > 0] * np.log(share[share > 0])).sum() / np.log(3)),
                     "largest_first_share": share.max()})
    d = pd.DataFrame(rows)
    base = d[d.experiment_id.str.startswith("BASE")].set_index("model")["val_NDCG@3"].idxmax()
    with common.start_run("EVAL04", __file__, "Final history-only comparison", {"n_boot": 2000, "n_perm": 10000, "correction": "Holm"}, seed=common.SEED,
                          scenario=SCENARIO["B"]) as run:
        d["best_baseline"] = d.model == base
        t = pd.DataFrame({m: paired(per[m] - per[base]) for m in d.model if m != base}).T
        t["p_holm"] = holm(t.p_sign_flip)
        d = d.merge(t.add_suffix("_vs_best"), left_on="model", right_index=True, how="left").sort_values("test_NDCG@3", ascending=False)
        # A second reference: the baseline that was best in the Week 12 package.
        w = pd.DataFrame({m: paired(per[m] - per[WEEK12]) for m in d.model if m != WEEK12}).T
        d = d.merge(w.add_suffix("_vs_week12_NMF"), left_on="model", right_index=True, how="left")
        se = per["Two-tower + NeuMF, C=3"] - per[base]
        run["other_metrics"] = {"best_baseline": base, "detectable_difference_80pct_power": round(float(2.8 * se.std(ddof=1) / len(se) ** .5), 6), "models": len(d), "test_firms": len(per[base])}
        run["output_path"] = common.save_csv(d, "EVAL04_final_comparison.csv")
    print(base, "\n", d.drop(columns=["run_ids", "experiment_id"]).round(4).to_string())


if __name__ == "__main__":
    main()
