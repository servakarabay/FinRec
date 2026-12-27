"""Tie-aware rating and ranking metrics for a three-item catalogue."""
from __future__ import annotations

from itertools import permutations

import numpy as np

from . import config as C

RELEVANT = 4.0      # a strategy is relevant when its rating is >= 4
PERMS = np.array(list(permutations(range(3))))


def rating_metrics(Y, P) -> dict:
    ok = np.isfinite(Y) & np.isfinite(P)
    e = P[ok] - Y[ok]
    return {"n_ratings": int(ok.sum()), "MAE": float(np.abs(e).mean()),
            "RMSE": float(np.sqrt((e ** 2).mean()))}


def ranking_per_profile(Y, P) -> dict:
    """Expected metrics over every ordering consistent with tied predictions
    (McSherry & Najork, 2008). Only rows with all three labels should be passed."""
    P = np.where(np.isfinite(P), P, 3.0).round(6)
    y, p = Y[:, PERMS], P[:, PERMS]                       # n x 6 x 3
    valid = (np.diff(p, axis=2) <= 0).all(2).astype(float)
    w = valid / valid.sum(1, keepdims=True)
    gain, disc = 2.0 ** y - 1, 1 / np.log2(np.arange(2, 5))
    ideal = 2.0 ** np.sort(Y, axis=1)[:, ::-1] - 1
    rel, nrel = (y >= RELEVANT), (Y >= RELEVANT).sum(1)
    out = {}
    for k in (1, 2, 3):
        out[f"NDCG@{k}"] = ((gain * disc)[:, :, :k].sum(2) * w).sum(1) / (ideal * disc)[:, :k].sum(1)
    for k in (1, 2):
        out[f"Precision@{k}"] = np.where(nrel > 0, (rel[:, :, :k].mean(2) * w).sum(1), np.nan)
    for k in (1, 2, 3):
        out[f"Recall@{k}"] = np.where(
            nrel > 0, (rel[:, :, :k].sum(2) * w).sum(1) / np.maximum(nrel, 1), np.nan)
    out["Top1_accuracy"] = ((y[:, :, 0] == Y.max(1)[:, None]) * w).sum(1)
    return out


def evaluate(Y, P, name, **meta) -> dict:
    full = np.isfinite(Y).all(1)
    r = {"model": name, **meta, **rating_metrics(Y, P),
         "coverage": float(np.isfinite(P[np.isfinite(Y)]).mean()),
         "n_ranked_profiles": int(full.sum()),
         "n_with_relevant": int((Y[full] >= RELEVANT).any(1).sum())}
    r.update({k: float(np.nanmean(v)) for k, v in ranking_per_profile(Y[full], P[full]).items()})
    top = P[full] == np.nanmax(P[full], 1, keepdims=True)
    share = (top / top.sum(1, keepdims=True)).mean(0)
    r["max_strategy_share_at_1"] = float(share.max())
    return r


def paired_bootstrap(Y, A, B, metric="NDCG@3", n_boot=2000, seed=C.SEED):
    """Mean difference A - B with a 95% paired percentile interval over companies."""
    full = np.isfinite(Y).all(1)
    d = ranking_per_profile(Y[full], A[full])[metric] - ranking_per_profile(Y[full], B[full])[metric]
    d = d[np.isfinite(d)]
    means = d[np.random.default_rng(seed).integers(0, len(d), (n_boot, len(d)))].mean(1)
    return float(d.mean()), *np.percentile(means, [2.5, 97.5]).tolist()


def auc(score, outcome) -> float:
    """Rank AUC (probability that a positive case has the higher score)."""
    import pandas as pd
    score, outcome = np.asarray(score, float), np.asarray(outcome, bool)
    ok = np.isfinite(score)
    r = pd.Series(score[ok]).rank().to_numpy()
    o = outcome[ok]
    n1, n0 = o.sum(), (~o).sum()
    return float((r[o].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else np.nan
