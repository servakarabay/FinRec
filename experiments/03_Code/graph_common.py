"""Shared helpers of EXP03A, EXP03B and EXP03C: graph edges, fallback and per-firm NDCG@3."""
import numpy as np

import common  # noqa: F401
from DATA02_temporal_split import load_setup, training_matrix, with_fallback  # noqa: F401
from EVAL01_ranking_metrics import SCENARIO, bootstrap_ci, per_profile, score_run  # noqa: F401
from finrec.benchmarks import expand

HISTORY = SCENARIO["B"]


def positives(s):
    """Company x strategy counts of training years with rating >= 4 (the graph edges)."""
    return training_matrix(s, "count")


def to_profiles(s, ids, R, scores):
    """Profile-level scores; a company without a positive edge has no graph score and uses the fallback."""
    return with_fallback(s, expand(s, ids, np.where(R.sum(1, keepdims=True) > 0, scores, np.nan)))


def ndcg(s, P, mask):
    return per_profile(s.Y[mask], P[mask])["NDCG@3"]
