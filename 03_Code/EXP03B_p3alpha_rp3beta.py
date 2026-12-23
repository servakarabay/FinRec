"""EXP03B - P3alpha (Cooper et al., 2014) and RP3beta (Paudel et al., 2017) on the training graph.

Score = probability of the three-step walk company-strategy-company-strategy. Transition probabilities are
raised to alpha; RP3beta divides by strategy popularity to the power beta. Deterministic, so no seeds."""
from itertools import product

import numpy as np
import pandas as pd

from graph_common import HISTORY, common, load_setup, ndcg, positives, score_run, to_profiles

ALPHA, BETA = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0), (0.1, 0.25, 0.5, 0.75, 1.0)


def walk_scores(R, alpha, beta):
    row = lambda A: np.divide(A, A.sum(1, keepdims=True), out=np.zeros_like(A), where=A.sum(1, keepdims=True) > 0)
    ui, iu = row(R) ** alpha, row(R.T) ** alpha
    return ui @ (iu @ ui) / R.sum(0) ** beta


def main():
    s = load_setup()
    ids, count = positives(s)
    grid = []
    for name, betas in (("P3alpha", (0.0,)), ("RP3beta", BETA)):
        with common.start_run("EXP03B", __file__, name, scenario=HISTORY) as run:
            best = None
            for edges, alpha, beta in product(("binary", "years"), ALPHA, betas):
                R = (count > 0).astype(float) if edges == "binary" else count
                P = to_profiles(s, ids, count, walk_scores(R, alpha, beta))
                v = ndcg(s, P, s.val).mean()
                grid.append({"model": name, "edges": edges, "alpha": alpha, "beta": beta, "val_NDCG@3": v})
                if best is None or v > best[0] + 1e-9:
                    best = (v, P, grid[-1])
            run["parameters"] = {k: best[2][k] for k in ("edges", "alpha", "beta")}
            score_run(run, s, best[1])
            run["output_path"] = common.save_predictions(s, best[1], f"EXP03B_{name.lower()}")
    common.save_csv(pd.DataFrame(grid), "EXP03B_validation_grid.csv")


if __name__ == "__main__":
    main()
