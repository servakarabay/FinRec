"""BASE06 - Company history: recency-weighted mean of the firm's own past ratings.

weight = gamma ** (years before FY2023). gamma = 1 is the plain mean and gamma = 0 is the last rating.
It was not in the Week 12 set. It is added because it is the simplest personalised rule on the same information."""
import numpy as np
import pandas as pd

from common import S, save_csv, save_predictions, start_run
from DATA02_temporal_split import load_setup, with_fallback
from EVAL01_ranking_metrics import SCENARIO, per_profile, score_run
from finrec.benchmarks import expand

GAMMAS = (0.0, 0.1, 0.25, 0.5, 0.75, 1.0)


def history_scores(s, gamma, Y=None, keep=None):
    """Firm-level weighted means of the training years; a tiny weight keeps the last rating per strategy when gamma is 0."""
    Y, m = s.Y if Y is None else Y, s.train if keep is None else s.train & keep
    w = np.maximum(gamma, 1e-4) ** (2023 - s.p.fiscal_year.to_numpy()[m])
    d, ok = pd.DataFrame(np.nan_to_num(Y[m]) * w[:, None], columns=S), np.isfinite(Y[m])
    num = d.groupby(s.company[m]).sum()
    den = pd.DataFrame(ok * w[:, None], columns=S).groupby(s.company[m]).sum()
    P = (num / den.where(den > 0)).fillna(pd.Series(np.nanmean(Y[m], axis=0), S))
    P[(den.sum(axis=1) == 0)] = np.nan
    return with_fallback(s, expand(s, P.index.to_numpy(), P.to_numpy()))


def main():
    s = load_setup()
    with start_run("BASE06", __file__, "Company history", scenario=SCENARIO["B"]) as run:
        out = {g: history_scores(s, g) for g in GAMMAS}
        grid = pd.DataFrame([{"gamma": g, "val_NDCG@3": per_profile(s.Y[s.val], P[s.val])["NDCG@3"].mean()} for g, P in out.items()])
        save_csv(grid, "BASE06_validation_grid.csv")
        g = grid.gamma[grid["val_NDCG@3"].idxmax()]
        run["parameters"] = {"gamma": g}
        score_run(run, s, out[g])
        run["output_path"] = save_predictions(s, out[g], "BASE06_history")
    print(grid)


if __name__ == "__main__":
    main()
