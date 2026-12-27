"""Learned models: financial feature-kNN and a feature-based factorization machine.
Neither needs a company ID or earlier ratings, so both support unseen companies."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

S = list(C.STRATEGIES)
FEATURES = ["S2", "S3", "S4"]          # need percentiles used as model features


class FeatureKNN:
    """Predict v1-style suitability as the weighted mean label of the k financially
    closest training profiles of the same peer class. Missing features are skipped and
    the squared distance is rescaled by the number of shared features."""

    def __init__(self, k=20, weighting="distance", min_shared=2):
        self.k, self.weighting, self.min_shared = k, weighting, min_shared

    def fit(self, X: np.ndarray, Y: np.ndarray, peer: np.ndarray, company=None):
        self.X, self.Y = np.asarray(X, float), np.asarray(Y, float)
        self.peer = np.asarray(peer)
        self.company = None if company is None else np.asarray(company)
        return self

    def distances(self, x, peer, min_shared=None):
        d = self.X - np.asarray(x, float)
        ok = np.isfinite(d)
        shared = ok.sum(1)
        dist = np.sqrt(np.where(ok, d, 0.0) ** 2 @ np.ones(d.shape[1]) /
                       np.maximum(shared, 1))
        bad = (shared < (min_shared or self.min_shared)) | (self.peer != peer)
        return np.where(bad, np.inf, dist)

    def neighbours(self, x, peer, exclude_company=None, k=None, label=None, min_shared=None):
        dist = self.distances(x, peer, min_shared)
        if exclude_company is not None and self.company is not None:
            dist = np.where(self.company == exclude_company, np.inf, dist)
        if label is not None:
            dist = np.where(np.isfinite(self.Y[:, label]), dist, np.inf)
        idx = np.argsort(dist, kind="stable")[: (k or self.k)]
        idx = idx[np.isfinite(dist[idx])]
        return idx, dist[idx]

    def predict_one(self, x, peer, exclude_company=None, min_shared=None):
        out = np.full(len(S), np.nan)
        for j in range(len(S)):
            idx, d = self.neighbours(x, peer, exclude_company, label=j, min_shared=min_shared)
            if len(idx):
                w = 1 / (d + 1.0) if self.weighting == "distance" else np.ones(len(d))
                out[j] = np.average(self.Y[idx, j], weights=w)
        return out

    def predict(self, X, peer, company=None, min_shared=None):
        company = [None] * len(X) if company is None else company
        return np.vstack([self.predict_one(x, p, c, min_shared)
                          for x, p, c in zip(np.asarray(X, float), peer, company)])


class FactorizationMachine:
    """Second-order FM (Rendle, 2010) trained with Adam and early stopping. Numpy only."""

    def __init__(self, k=8, lr=0.02, reg=1e-3, epochs=600, patience=40, seed=C.SEED):
        self.k, self.lr, self.reg = k, lr, reg
        self.epochs, self.patience, self.seed = epochs, patience, seed

    @staticmethod
    def design(X, peer, strategy):
        """One-hot strategy + one-hot peer class + centred percentiles + missing flags."""
        X = np.asarray(X, float)
        miss = ~np.isfinite(X)
        z = np.where(miss, 0.0, (X - 50.0) / 50.0)
        a = np.eye(len(S))[strategy]
        b = np.column_stack([np.asarray(peer) == c for c in C.PEER_CLASSES]).astype(float)
        return np.column_stack([a, b, z, miss.astype(float)])

    def _forward(self, A):
        q = A @ self.V
        return self.b + A @ self.w + 0.5 * (q ** 2 - (A ** 2) @ (self.V ** 2)).sum(1), q

    def fit(self, A, y, A_val, y_val):
        rng = np.random.default_rng(self.seed)
        self.b, self.w = float(y.mean()), np.zeros(A.shape[1])
        self.V = rng.normal(0, 0.05, (A.shape[1], self.k))
        par = [np.array(self.b), self.w, self.V]
        m = [np.zeros_like(x) for x in par]
        v = [np.zeros_like(x) for x in par]
        best, wait, A2 = (np.inf, None), 0, A ** 2
        for t in range(1, self.epochs + 1):
            self.b, self.w, self.V = par
            pred, q = self._forward(A)
            e = 2 * (pred - y) / len(y)
            grads = [e.sum(), A.T @ e + self.reg * self.w,
                     A.T @ (e[:, None] * q) - (A2.T @ e)[:, None] * self.V + self.reg * self.V]
            for i, g in enumerate(grads):
                m[i] = 0.9 * m[i] + 0.1 * g
                v[i] = 0.999 * v[i] + 0.001 * g ** 2
                par[i] = par[i] - self.lr * (m[i] / (1 - 0.9 ** t)) / (
                    np.sqrt(v[i] / (1 - 0.999 ** t)) + 1e-8)
            self.b, self.w, self.V = par
            loss = float(np.mean((self._forward(A_val)[0] - y_val) ** 2))
            if loss < best[0] - 1e-6:
                best, wait = (loss, [p.copy() for p in par]), 0
            else:
                wait += 1
                if wait >= self.patience:
                    break
        self.b, self.w, self.V = best[1]
        self.val_mse = best[0]
        return self

    def predict(self, A):
        return np.clip(self._forward(A)[0], 1, 5)

    def predict_matrix(self, X, peer):
        n = len(X)
        return np.column_stack([self.predict(self.design(X, peer, np.full(n, j)))
                                for j in range(len(S))])


class LaggedRidge:
    """Scenario B: next-year v1-style rating from last year's percentiles only.
    Closed-form ridge per strategy; missing lags are set to the median (50) and flagged."""

    def __init__(self, alpha=10.0):
        self.alpha = alpha

    @staticmethod
    def design(X):
        X = np.asarray(X, float)
        miss = ~np.isfinite(X)
        z = np.where(miss, 0.0, (X - 50.0) / 50.0)
        return np.column_stack([np.ones(len(X)), z, np.maximum(z, 0) ** 2, miss.astype(float)])

    def fit(self, X, Y):
        A, self.coef = self.design(X), []
        P = self.alpha * np.eye(A.shape[1])
        P[0, 0] = 0
        for j in range(Y.shape[1]):
            ok = np.isfinite(Y[:, j])
            self.coef.append(np.linalg.solve(A[ok].T @ A[ok] + P, A[ok].T @ Y[ok, j]))
        self.coef = np.array(self.coef)
        return self

    def predict(self, X):
        return np.clip(self.design(X) @ self.coef.T, 1, 5)


def label_matrix(labels: pd.DataFrame, user_ids, valid_only=True) -> np.ndarray:
    d = labels[~labels.label_invalid] if valid_only else labels
    return (d.pivot(index="user_id", columns="strategy_id", values="target_rating")
            .reindex(index=user_ids, columns=S).to_numpy(float))
