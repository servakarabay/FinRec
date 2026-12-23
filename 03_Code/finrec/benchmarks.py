"""Coursework model families re-run on the common temporal protocol.

HW3 (user-kNN, SVD, NMF) and the graph notebook (random walk, DeepWalk) are re-keyed on the
company, because their original company-year IDs never repeat in a later year. Each model
sees one matrix: the mean 2020-2023 rating per company and strategy. Nothing here is used
at inference time. Needs scikit-surprise and gensim (requirements-benchmarks.txt)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from . import evaluation as E

S = list(C.STRATEGIES)


def training_matrix(s, what="mean"):
    """Company x strategy matrix from training years: mean rating, or years with rating >= 4."""
    ids = np.array(sorted(set(s.company[s.train])))
    Y = pd.DataFrame(s.Y[s.train], columns=S, index=s.company[s.train])
    g = (Y if what == "mean" else (Y >= E.RELEVANT).astype(float)).groupby(level=0)
    M = (g.mean() if what == "mean" else g.sum()).reindex(ids)
    return ids, M.to_numpy(float)


def expand(s, ids, P):
    """Company-level predictions to profile rows; NaN when the company is unknown."""
    pos = {c: i for i, c in enumerate(ids)}
    out = np.full_like(s.X, np.nan)
    for r, c in enumerate(s.company):
        if c in pos:
            out[r] = P[pos[c]]
    return out


# --------------------------------------------------------------------- HW3 models
def hw3_algorithms():
    from surprise import NMF, SVD, KNNBasic
    knn = lambda name: KNNBasic(k=40, min_k=1, sim_options={"name": name, "user_based": True}, verbose=False)
    return {"HW3 user-kNN (cosine)": knn("cosine"), "HW3 user-kNN (Pearson)": knn("pearson"),
            "HW3 SVD": SVD(n_factors=20, n_epochs=20, random_state=42),
            "HW3 NMF": NMF(n_factors=20, n_epochs=50, random_state=42)}


def reproduce_hw3(labels) -> pd.DataFrame:
    """Original HW3 protocol: company-year IDs and a random 80/20 split (leaks the future)."""
    from surprise import Dataset, Reader, accuracy
    from surprise.model_selection import train_test_split
    d = Dataset.load_from_df(labels[["user_id", "strategy_id", "target_rating"]], Reader(rating_scale=(1, 5)))
    tr, te = train_test_split(d, test_size=0.2, random_state=42)
    rows = []
    for name, algo in hw3_algorithms().items():
        pred = algo.fit(tr).test(te)
        rows.append({"model": name, "RMSE": accuracy.rmse(pred, verbose=False),
                     "MAE": accuracy.mae(pred, verbose=False), "n_test": len(pred)})
    return pd.DataFrame(rows)


def hw3_on_common_protocol(s) -> dict:
    from surprise import Dataset, Reader
    ids, M = training_matrix(s)
    i, j = np.where(np.isfinite(M))
    long = pd.DataFrame({"u": ids[i], "i": np.array(S)[j], "r": M[i, j]})
    tr = Dataset.load_from_df(long, Reader(rating_scale=(1, 5))).build_full_trainset()
    out = {}
    for name, algo in hw3_algorithms().items():
        algo.fit(tr)
        out[name] = expand(s, ids, np.array([[algo.predict(u, k).est for k in S] for u in ids]))
    return out


# ------------------------------------------------------------------- graph models
def bipartite(M):
    """Symmetric adjacency of the company-strategy graph (companies first)."""
    W = np.nan_to_num(M)
    n, k = W.shape
    A = np.zeros((n + k, n + k))
    A[:n, n:], A[n:, :n] = W, W.T
    return A


def random_walk_scores(M, restart, lift):
    """Random walk with restart from every company; score = visit probability per strategy.
    lift divides by the strategy's stationary share, which removes popularity."""
    A, n = bipartite(M), len(M)
    d = A.sum(1)
    T = np.divide(A, d[:, None], out=np.zeros_like(A), where=d[:, None] > 0)
    V = restart * np.linalg.solve((np.eye(len(A)) - (1 - restart) * T).T, np.eye(len(A))[:, :n]).T[:, n:]
    V = np.where(d[:n, None] > 0, V, np.nan)
    V = V / V.sum(1, keepdims=True)
    return V / (d[n:] / d[n:].sum()) if lift else V


def deepwalk_scores(M, dim, window, seed, walks=20, length=20):
    """Weighted truncated walks + skip-gram; score = cosine(company, strategy)."""
    from gensim.models import Word2Vec
    A, n = bipartite(M), len(M)
    d = A.sum(1)
    live = np.where(d > 0)[0]
    cum = np.cumsum(np.divide(A, d[:, None], out=np.zeros_like(A), where=d[:, None] > 0), axis=1)
    rng = np.random.default_rng(seed)
    cur = np.repeat(live, walks)
    path = [cur]
    for _ in range(length - 1):
        cur = np.minimum((cum[cur] < rng.random(len(cur))[:, None]).sum(1), len(A) - 1)
        path.append(cur)
    corpus = np.column_stack(path)[rng.permutation(len(live) * walks)].astype(str).tolist()
    w = Word2Vec(corpus, vector_size=dim, window=window, min_count=0, sg=1, hs=1, negative=0,
                 workers=1, seed=seed, epochs=3)
    out = np.full(M.shape, np.nan)
    Z = np.array([w.wv.get_vector(str(n + j), norm=True) for j in range(M.shape[1])])
    for i in live[live < n]:
        out[i] = Z @ w.wv.get_vector(str(i), norm=True)
    return out


def calibrate(score, M_mean):
    """Graph scores are not ratings: one linear map fitted on training companies (order kept)."""
    ok = np.isfinite(score) & np.isfinite(M_mean)
    b, a = np.polyfit(score[ok], M_mean[ok], 1)
    return np.clip(a + max(b, 1e-9) * score, 1, 5)


def tune_graph(s, seeds=(1, 2, 3)):
    """Graph type and settings are chosen on 2024 ranking quality (NDCG@3)."""
    ids, mean = training_matrix(s)
    _, count = training_matrix(s, "count")
    graphs = {"weighted (mean rating)": mean, "binary (years rated >= 4)": count}
    fallback = np.nanmean(s.Y[s.train], axis=0)
    rows, best = [], {}

    def add(family, score, **meta):
        P = expand(s, ids, calibrate(score, mean))
        F = np.where(np.isfinite(P), P, fallback)
        r = E.evaluate(s.Y[s.val], F[s.val], family, **meta)
        rows.append(r)
        if family not in best or r["NDCG@3"] > best[family][0]:
            best[family] = (r["NDCG@3"], P, meta)

    for g, M in graphs.items():
        for restart in (0.15, 0.5, 0.8):
            for lift in (False, True):
                add("Random walk with restart", random_walk_scores(M, restart, lift),
                    graph=g, restart=restart, popularity_lift=lift)
        for dim in (8, 32):
            for window in (2, 5):
                sc = np.mean([deepwalk_scores(M, dim, window, q) for q in seeds], axis=0)
                add("DeepWalk", sc, graph=g, dim=dim, window=window, seeds=len(seeds))
    isolated = {g: int((np.nan_to_num(M).sum(1) == 0).sum()) for g, M in graphs.items()}
    return pd.DataFrame(rows), {k: v[1] for k, v in best.items()}, {k: v[2] for k, v in best.items()}, isolated


# -------------------------------------------------- personalisation and distribution
def recommendation_profile(P) -> dict:
    """How concentrated and how company-specific the ranked lists are (complete rows only)."""
    P = P[np.isfinite(P).all(1)].round(6)
    if not len(P):
        return {}
    top = P == P.max(1, keepdims=True)
    share = (top / top.sum(1, keepdims=True)).mean(0)
    order = pd.Series([tuple(x) for x in np.argsort(-P, axis=1, kind="stable")])
    tied = (np.diff(np.sort(P, axis=1), axis=1) == 0).any(1)
    q = order.value_counts(normalize=True).to_numpy()
    h = lambda v, n: abs(float(-(v[v > 0] * np.log(v[v > 0])).sum() / np.log(n)))
    return {**{f"top1_share_{k}": float(x) for k, x in zip(S, share)},
            "top1_entropy": h(share, 3), "distinct_rankings": int(len(q)), "ranking_entropy": h(q, 6),
            "share_with_ties": float(tied.mean()), "between_company_sd": float(P.std(0).mean())}
