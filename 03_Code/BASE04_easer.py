"""BASE04 - EASE^R (Steck, 2019): closed-form item-item model, lambda chosen on FY2024."""
from itertools import product

import numpy as np
import pandas as pd

from BASE03_itemknn import score_history
from common import save_csv, save_predictions, start_run
from DATA02_temporal_split import load_setup, training_matrix
from EVAL01_ranking_metrics import SCENARIO, per_profile, score_run


def ease_weights(R, lam):
    P = np.linalg.inv(R.T @ R + lam * np.eye(R.shape[1]))
    B = -P / np.diag(P)
    np.fill_diagonal(B, 0)
    return B


def main():
    s = load_setup()
    with start_run("BASE04", __file__, "EASE^R", scenario=SCENARIO["B"]) as run:
        ids, count = training_matrix(s, "count")
        grid, best = [], None
        for lam, binary in product((0.1, 1, 10, 100, 1000), (False, True)):
            R = (count > 0).astype(float) if binary else count
            P = score_history(s, ids, R, R @ ease_weights(R, lam))
            v = per_profile(s.Y[s.val], P[s.val])["NDCG@3"].mean()
            grid.append({"lambda": lam, "binary": binary, "val_NDCG@3": v})
            if best is None or v > best[0] + 1e-9:
                best = (v, P, grid[-1])
        save_csv(pd.DataFrame(grid), "BASE04_validation_grid.csv")
        run["parameters"] = {k: best[2][k] for k in ("lambda", "binary")}
        score_run(run, s, best[1])
        run["output_path"] = save_predictions(s, best[1], "BASE04_easer")


if __name__ == "__main__":
    main()
