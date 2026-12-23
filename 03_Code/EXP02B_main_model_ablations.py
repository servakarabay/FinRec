"""EXP02B - The three hypotheses of docs/HYPOTHESES.md, tested on the two-stage main model.

Every variant is tuned again on the same grid. One confirmatory test per hypothesis, Holm-corrected over the three.
H2 adds past ratios, size, peer class and sector, so its variant uses more information than the main model."""
import numpy as np
import pandas as pd

import common
from DATA02_temporal_split import load_setup
from EVAL01_ranking_metrics import SCENARIO, per_profile
from EXP01_two_stage import register, two_stage
from EXP03D_comparison import paired

FEATURES = "B+: history plus past ratios, size, peer class and sector (up to FY2023)"


def holm(p):
    p = np.asarray(p, float)
    o = np.argsort(p)
    adj = np.maximum.accumulate(p[o] * (len(p) - np.arange(len(p))))
    return np.minimum(adj, 1)[np.argsort(o)]


def seed_mean(s, name):
    """Per-firm test metrics of the newest run of every seed of one model, averaged over seeds."""
    runs = {r["seed"]: r for r in common.read_registry() if r["model"] == name and r["status"] == "executed"}
    P = [common.load_predictions(s, r["output_path"].split("/")[-1][:-4]) for r in runs.values()]
    return np.mean([per_profile(s.Y[s.test], x[s.test])["NDCG@3"] for x in P], 0), " ".join(r["run_id"] for r in runs.values())


def main():
    s = load_setup()
    rows, grids = [], []
    main_, ids = seed_mean(s, "Two-tower + NeuMF, C=3")
    first, first_ids = seed_mean(s, "Two-tower retriever only")
    per = {"main": main_, "H3": first}
    for h, kw, name, scenario in (("H1", {"history": "mean"}, "Main model, mean history only", SCENARIO["B"]),
                                  ("H2", {"features": True}, "Main model + firm features", FEATURES)):
        fits, grid = two_stage(s, cs=(3,), **kw)
        grids += [{"variant": h, **g} for g in grid]
        per[h] = register(s, name, *fits[3], rows, "EXP02B", __file__, {"hypothesis": h, **kw, "candidates": 3}, scenario)
    common.save_csv(pd.DataFrame(grids), "EXP02B_validation_grid.csv")
    common.save_csv(pd.DataFrame(rows), "EXP02B_variants.csv")
    years = pd.Series(s.company).map(pd.Series(s.company[s.train]).value_counts()).fillna(0).to_numpy()[s.test][np.isfinite(s.Y[s.test]).all(1)]
    run_ids = {"H1": rows[0]["run_ids"], "H2": rows[1]["run_ids"], "H3": first_ids}
    text = {"H1": "main - mean history only", "H2": "with features - main", "H3": "main - retriever only"}
    diff = {"H1": main_ - per["H1"], "H2": per["H2"] - main_, "H3": main_ - per["H3"]}
    d = pd.DataFrame([{"hypothesis": h, "contrast": text[h], "main_run_ids": ids, "variant_run_ids": run_ids[h], "variant_NDCG@3": per[h].mean(),
                       "main_NDCG@3": main_.mean(), **paired(diff[h]), "difference_firms_without_history": diff[h][years == 0].mean(),
                       "difference_firms_with_history": diff[h][years > 0].mean()} for h in ("H1", "H2", "H3")])
    d["p_holm"] = holm(d.p_sign_flip)
    d["supported"] = (d.p_holm < 0.05) & (d.difference > 0)
    with common.start_run("EXP02B", __file__, "Hypothesis tests H1-H3", {"n_boot": 2000, "n_perm": 10000, "correction": "Holm"}, seed=common.SEED) as run:
        run["other_metrics"] = {f"{r.hypothesis}_{k}": getattr(r, k) for r in d.itertuples() for k in ("difference", "p_holm")}
        run["output_path"] = common.save_csv(d, "EXP02B_hypotheses.csv")
    print(d.T.to_string())


if __name__ == "__main__":
    main()
