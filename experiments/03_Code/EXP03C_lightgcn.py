"""EXP03C - LightGCN (He et al., 2020) with a layer-depth experiment and three seeds.

Numpy implementation. Final embeddings = mean over layers 0..L of the normalized adjacency applied to the
free embeddings; BPR loss, L2 penalty, Adam. A company linked to all three strategies has no negative
item and gives no BPR pair. Settings, epoch and depth are chosen on FY2024 only; depth 0 is BPR-MF."""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")      # one thread per worker process

from itertools import product
from multiprocessing import Pool

import numpy as np
import pandas as pd

from graph_common import HISTORY, bootstrap_ci, common, load_setup, ndcg, positives, score_run, to_profiles

SEEDS, LAYERS = (1, 2, 3), (0, 1, 2, 3, 4)
GRID = list(product(("binary", "years"), (1e-4, 1e-2)))     # edge weights, L2
DIM, LR, EPOCHS, EVERY, PATIENCE = 32, 0.01, 300, 10, 8


def propagation(R, layers):
    """Mean of A^0..A^L with A = D^-1/2 [0 R; R' 0] D^-1/2. Symmetric, so it is its own adjoint."""
    n, m = R.shape
    A = np.zeros((n + m, n + m))
    A[:n, n:], A[n:, :n] = R, R.T
    d = A.sum(1)
    inv = np.divide(1.0, np.sqrt(d), out=np.zeros_like(d), where=d > 0)
    A = inv[:, None] * A * inv
    M, P = np.eye(n + m), np.eye(n + m)
    for _ in range(layers):
        P = P @ A
        M = M + P
    return M / (layers + 1)


def bpr_loss_grad(E0, M, n, u, i, j, reg):
    """BPR loss and its gradient with respect to the layer-0 embeddings."""
    E = M @ E0
    eu, ei, ej = E[u], E[n + i], E[n + j]
    x = (eu * (ei - ej)).sum(1)
    nodes = np.concatenate([u, n + i, n + j])
    loss = np.logaddexp(0, -x).mean() + reg * (E0[nodes] ** 2).sum() / (2 * len(u))
    g = (-1 / (1 + np.exp(x)) / len(u))[:, None]
    G = np.zeros_like(E)
    np.add.at(G, nodes, np.concatenate([g * (ei - ej), g * eu, -g * eu]))
    grad = M.T @ G + reg * np.bincount(nodes, minlength=len(E0))[:, None] * E0 / len(u)
    return loss, grad


def train(s, ids, count, layers, edges, reg, seed):
    """Best validation epoch of one model: (validation NDCG@3, epoch, profile scores, company embeddings)."""
    B = (count > 0).astype(float)
    M, n = propagation(B if edges == "binary" else count, layers), len(B)
    rng = np.random.default_rng(seed)
    E0 = rng.normal(0, 0.1, (n + B.shape[1], DIM))
    u, i = np.nonzero(B)
    ok = B[u].sum(1) < B.shape[1]
    u, i = u[ok], i[ok]
    m1, m2, best, wait = np.zeros_like(E0), np.zeros_like(E0), None, 0
    for t in range(1, EPOCHS + 1):
        pick = np.where(B[u] == 0, rng.random((len(u), B.shape[1])), -1)
        _, g = bpr_loss_grad(E0, M, n, u, i, pick.argmax(1), reg)
        m1, m2 = 0.9 * m1 + 0.1 * g, 0.999 * m2 + 0.001 * g ** 2
        E0 = E0 - LR * (m1 / (1 - 0.9 ** t)) / (np.sqrt(m2 / (1 - 0.999 ** t)) + 1e-8)
        if t % EVERY == 0:
            E = M @ E0
            P = to_profiles(s, ids, count, E[:n] @ E[n:].T)
            v = ndcg(s, P, s.val).mean()
            if best is None or v > best[0] + 1e-9:
                best, wait = (v, t, P, E[:n]), 0
            else:
                wait += 1
                if wait >= PATIENCE:
                    break
    return best


def job(a):
    s = load_setup()
    ids, count = positives(s)
    return a, train(s, ids, count, *a)


def main():
    s = load_setup()
    jobs = [(L, e, r, q) for L in LAYERS for e, r in GRID for q in SEEDS]
    with Pool(min(4, os.cpu_count() or 1)) as pool:
        out = dict(pool.map(job, jobs, chunksize=1))
    grid = pd.DataFrame([{"layers": a[0], "edges": a[1], "l2": a[2], "seed": a[3], "best_epoch": b[1], "val_NDCG@3": b[0]} for a, b in out.items()])
    common.save_csv(grid, "EXP03C_validation_grid.csv")
    mean = grid.groupby(["layers", "edges", "l2"])["val_NDCG@3"].mean()
    rows, tests = [], {}
    for L in LAYERS:
        edges, reg = mean[L].idxmax()
        ids, val, test = [], [], []
        for q in SEEDS:
            with common.start_run("EXP03C", __file__, f"LightGCN, {L} layers", {"layers": L, "edges": edges, "l2": reg, "dim": DIM, "lr": LR},
                                  seed=q, scenario=HISTORY, notes="seconds covers scoring only; the grid is trained once for all runs") as run:
                v, epoch, P, _ = out[(L, edges, reg, q)]
                run["other_metrics"] = {"best_epoch": epoch}
                score_run(run, s, P)
                run["output_path"] = common.save_predictions(s, P, f"EXP03C_lightgcn_L{L}_seed{q}")
            ids.append(run["run_id"]); val.append(run["val_ndcg"]); test.append(ndcg(s, P, s.test))
        t = np.mean(test, axis=0)
        lo, hi = bootstrap_ci(t)
        means = [x.mean() for x in test]
        rows.append({"layers": L, "run_ids": " ".join(ids), "edges": edges, "l2": reg, "val_NDCG@3_mean": np.mean(val), "val_sd": np.std(val, ddof=1),
                     "test_NDCG@3_mean": np.mean(means), "test_sd": np.std(means, ddof=1), "test_ci95_low": lo, "test_ci95_high": hi})
    d = pd.DataFrame(rows)
    d["selected_on_validation"] = d["val_NDCG@3_mean"] == d["val_NDCG@3_mean"].max()
    common.save_csv(d, "EXP03C_layer_depth.csv")
    print(d.to_string())


if __name__ == "__main__":
    main()
