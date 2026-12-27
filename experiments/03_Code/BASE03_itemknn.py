"""BASE03 - ItemKNN: item-item cosine on company histories, settings chosen on FY2024."""
from itertools import product

import numpy as np
import pandas as pd

from common import save_csv, save_predictions, start_run
from DATA02_temporal_split import load_setup, training_matrix, with_fallback
from EVAL01_ranking_metrics import SCENARIO, per_profile, score_run
from finrec.benchmarks import expand


def item_scores(R, k, shrink):
    """Classic ItemKNN: self-similarity is removed, so at most two neighbours exist here."""
    G = R.T @ R
    n = np.sqrt(np.diag(G))
    W = G / (np.outer(n, n) + shrink)
    np.fill_diagonal(W, 0)
    for j in range(len(W)):
        W[np.argsort(-W[:, j], kind="stable")[k:], j] = 0
    return R @ W


def score_history(s, ids, R, scores):
    """Profile-level scores; companies without any positive history use the fallback."""
    return with_fallback(s, expand(s, ids, np.where(R.sum(1, keepdims=True) > 0, scores, np.nan)))


def main():
    s = load_setup()
    with start_run("BASE03", __file__, "ItemKNN", scenario=SCENARIO["B"]) as run:
        ids, count = training_matrix(s, "count")
        grid, best = [], None
        for k, shrink, binary in product((1, 2), (0, 10, 100), (False, True)):
            R = (count > 0).astype(float) if binary else count
            P = score_history(s, ids, R, item_scores(R, k, shrink))
            v = per_profile(s.Y[s.val], P[s.val])["NDCG@3"].mean()
            grid.append({"k": k, "shrink": shrink, "binary": binary, "val_NDCG@3": v})
            if best is None or v > best[0] + 1e-9:
                best = (v, P, grid[-1])
        save_csv(pd.DataFrame(grid), "BASE03_validation_grid.csv")
        run["parameters"] = {k: best[2][k] for k in ("k", "shrink", "binary")}
        score_run(run, s, best[1])
        run["output_path"] = save_predictions(s, best[1], "BASE03_itemknn")


if __name__ == "__main__":
    main()
