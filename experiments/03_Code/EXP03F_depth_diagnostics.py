"""EXP03F - Why more LightGCN layers hurt: how alike the company embeddings and the lists become with depth.

Settings per depth are the ones EXP03C chose on FY2024; depths 6 and 8 reuse the four-layer setting."""
import numpy as np
import pandas as pd

import common
from DATA02_temporal_split import load_setup
from EVAL01_ranking_metrics import SCENARIO, per_profile
from EXP03C_lightgcn import train
from graph_common import positives

SEEDS = (1,) if common.SMOKE else (1, 2, 3)
DEPTHS = (1, 4) if common.SMOKE else (0, 1, 2, 3, 4, 6, 8)


def main():
    s = load_setup()
    ids, n = positives(s)
    chosen = pd.read_csv(common.RESULTS / "EXP03C_layer_depth.csv").set_index("layers")
    linked, degree, rows = n.sum(1) > 0, (n > 0).sum(0), []
    with common.start_run("EXP03F", __file__, "LightGCN depth diagnostics", {"depths": str(DEPTHS)}, seed=",".join(map(str, SEEDS)), scenario=SCENARIO["B"]) as run:
        for L in DEPTHS:
            c = chosen.loc[min(L, 4)]
            for q in SEEDS:
                _, _, P, E = train(s, ids, n, L, c.edges, c.l2, q)
                U = E[linked] / np.linalg.norm(E[linked], axis=1, keepdims=True)
                C = np.abs(U @ U.T)
                score = P[s.test & np.isin(s.company, ids[linked])]
                order = np.argsort(-score, 1)
                by_degree = np.argsort(-degree)
                rows.append({"layers": L, "seed": q, "mean_abs_cosine_between_firms": (C.sum() - len(C)) / (len(C) * (len(C) - 1)),
                             "share_of_lists_in_popularity_order": (order == by_degree).all(1).mean(), "distinct_lists": len({tuple(o) for o in order}),
                             "largest_first_share": np.bincount(order[:, 0], minlength=3).max() / len(order),
                             "test_NDCG@3": per_profile(s.Y[s.test], P[s.test])["NDCG@3"].mean()})
        d = pd.DataFrame(rows).groupby("layers").mean().drop(columns="seed").reset_index()
        run["other_metrics"] = {f"cosine_L{int(r.layers)}": r.mean_abs_cosine_between_firms for r in d.itertuples()}
        run["output_path"] = common.save_csv(d, "EXP03F_depth_diagnostics.csv")
    print(d.round(4).to_string())


if __name__ == "__main__":
    main()
