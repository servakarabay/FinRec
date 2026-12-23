"""Explain one row group of submission.csv: what the main model saw, what it scored and what the EXP05 rule changed.

    python explain.py --user C0002 --submission              the file as submitted
    python explain.py --user C0002 --submission --cap 0.50   the same firm under another cap (nothing is saved)

The engine view (explain.py without --submission) reads FY2025 ratios. This view reads ratings up to FY2023 only."""
import numpy as np
import pandas as pd

import common
from DATA02_temporal_split import load_setup
from EVAL04_final_comparison import history_models
from EXP03B_p3alpha_rp3beta import walk_scores
from EXP05_business_rule import MAIN, mean_scores, rerank, solvency_guard
from finrec import config as C
from graph_common import positives


def order(row):
    return " > ".join(common.S[j] for j in np.argsort(-row, kind="stable"))


def report(company, cap=None):
    s = load_setup()
    row = np.where(s.test & (s.company == company))[0]
    if not len(row):
        raise LookupError(f"{company} has no FY{C.TEST_YEAR} row in submission.csv")
    i, curve = row[0], pd.read_csv(common.RESULTS / "EXP05_constraint_curve.csv")
    cap = float(curve.cap[curve.chosen].iloc[0]) if cap is None else cap
    P, _ = mean_scores(s, MAIN)
    guard = solvency_guard(s)
    Q, offset, met = rerank(P[s.test], guard[s.test], cap)
    k = np.where(np.where(s.test)[0] == i)[0][0]
    final, name = Q[k], s.p.company_name[i]
    out = [f"User      {company}_{C.TEST_YEAR}", f"Company   {name}", "", "Past ratings the model may read (5 = largest need, - = no valid rating)"]
    h = s.p[(s.p.company_id == company) & s.train].sort_values("fiscal_year")
    out += [f"   FY{y}  " + "  ".join(f"{a} {'-' if np.isnan(v) else int(v)}" for a, v in zip(common.S, s.Y[j])) for j, y in zip(h.index, h.fiscal_year)]
    if not len(h):
        out += ["   none: the firm is new, so it gets the order learned for firms without history"]
    out += ["", "Step 1-2  Two-tower + NeuMF, probability of being the first need, mean of the seeds",
            "   " + "  ".join(f"{a} {np.exp(v):.3f}" for a, v in zip(common.S, P[i])) + f"   order {order(P[i])}"]
    out += ["", f"Step 3    Business rule, cap {cap:.0%}" + ("" if met else " (cap cannot be met)"),
            "   offsets " + "  ".join(f"{a} -{v:.3f}" for a, v in zip(common.S, offset)),
            "   solvency guard: " + ("active, S2 stays first" if guard[i] and cap < 1 else "not active")]
    out += ["", "Final list"] + [f"   {r}. {common.S[j]} {C.STRATEGIES[common.S[j]]}" for r, j in enumerate(np.argsort(-final, kind="stable"), 1)]
    if order(final) != order(P[i]):
        out += ["   The rule changed the model's order."]
    ids, n = positives(s)
    where = np.where(ids == company)[0]
    out += ["", "Graph evidence (training graph, link = a year rated 4 or 5)"]
    if len(where) and n[where[0]].sum() > 0:
        u = where[0]
        own = [f"{a} ({int(n[u, j])} years, shared with {int((n[:, j] > 0).sum()) - 1} firms)" for j, a in enumerate(common.S) if n[u, j] > 0]
        w = walk_scores(n, 1.0, 0.0)[u]
        out += ["   linked to " + ", ".join(own), "   three-step walk ends at " + "  ".join(f"{a} {v:.2f}" for a, v in zip(common.S, w / w.sum()))]
    else:
        out += ["   no link, so graph models can only return the average order"]
    out += ["", "Other models on the same information"]
    out += [f"   {m:<24}{order(np.mean(v[3], 0)[i])}" for m, v in history_models(s).items() if m in ("Company history", "SVD", "P3alpha", "LightGCN, 1 layer")]
    y = s.Y[i]
    out += ["", "FY2025 labels, for checking only: " + "  ".join(f"{a} {'-' if np.isnan(v) else int(v)}" for a, v in zip(common.S, y)),
            "The labels are a rule of reported ratios. This is decision support, not investment advice."]
    return "\n".join(out)
