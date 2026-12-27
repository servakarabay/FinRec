"""BASE05B - Matrix factorization with settings chosen on FY2024. BASE05 keeps the fixed HW3 settings.

NMF and SVD (scikit-surprise) are fitted to the mean FY2020-2023 rating per firm and strategy, three seeds per setting."""
from itertools import product

import numpy as np
import pandas as pd

import common
from DATA02_temporal_split import load_setup, training_matrix, with_fallback
from EVAL01_ranking_metrics import SCENARIO, per_profile, score_run
from finrec.benchmarks import expand

SEEDS = (1,) if common.SMOKE else (1, 2, 3)
GRID = {"NMF": [dict(n_factors=f, n_epochs=e, reg_pu=r, reg_qi=r) for f, e, r in product((2, 5, 20), (50, 100), (0.02, 0.06, 0.2))],
        "SVD": [dict(n_factors=f, n_epochs=e, lr_all=l, reg_all=r) for f, e, l, r in product((2, 5, 20), (50, 200), (0.005, 0.02), (0.02, 0.1))]}


def main():
    import surprise
    s = load_setup()
    ids, M = training_matrix(s)
    i, j = np.where(np.isfinite(M))
    long = pd.DataFrame({"u": ids[i], "i": np.array(common.S)[j], "r": M[i, j]})
    data = surprise.Dataset.load_from_df(long, surprise.Reader(rating_scale=(1, 5))).build_full_trainset()

    def fit(kind, c, q):
        m = getattr(surprise, kind)(**c, random_state=q).fit(data)
        return with_fallback(s, expand(s, ids, np.array([[m.predict(u, k).est for k in common.S] for u in ids])))

    rows = []
    for kind, grid in GRID.items():
        best = None
        for c in grid[:2] if common.SMOKE else grid:
            Ps = [fit(kind, c, q) for q in SEEDS]
            v = np.mean([per_profile(s.Y[s.val], P[s.val])["NDCG@3"].mean() for P in Ps])
            rows.append({"model": kind, **c, "val_NDCG@3": v})
            if best is None or v > best[0]:
                best = (v, c, Ps)
        for q, P in zip(SEEDS, best[2]):
            with common.start_run("BASE05B", __file__, f"{kind}, tuned", best[1], seed=q, scenario=SCENARIO["B"]) as run:
                score_run(run, s, P)
                run["output_path"] = common.save_predictions(s, P, f"BASE05B_{kind.lower()}_tuned_seed{q}")
    common.save_csv(pd.DataFrame(rows), "BASE05B_validation_grid.csv")


if __name__ == "__main__":
    main()
