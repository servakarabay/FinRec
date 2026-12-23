"""EXP05 - Proposed experimental constraint (NOT the instructor's CP1 constraint, which we have not received).

Balanced first advice with a solvency guard:
  1. No strategy may be the first advice of more than `cap` of the firms scored in one year.
  2. A firm whose latest filing up to FY2023 shows High leverage (adverse percentile >= 80), or equity that is
     zero, negative or below 1% of assets, always keeps S2 - Reduce Debt first.
Why: the main model puts S2 first for about 60% of firms, while S2 has the highest label for about 48% (EXP05_label_first_share).
Leverage is persistent and margins are not, so a model trained on history leans to the need that is easiest to predict.

Method: one offset per strategy is subtracted from the scores until the cap holds. Firms with the same scores get the
same advice. No label is used. Settings are compared on FY2024. Selection rule, fixed before the test year was scored:
the tightest cap that is met and costs at most 0.01 NDCG@3 on FY2024."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import common
from DATA02_temporal_split import load_setup, with_fallback
from EVAL01_ranking_metrics import SCENARIO, bootstrap_ci, per_profile
from EXP03D_comparison import paired

CAPS = (1.0, 0.60, 0.55, 0.50, 0.45, 0.42, 0.40, 0.38, 0.36, 0.34)
MAX_LOSS, STEP, S2 = 0.01, 0.005, 0
MAIN = "Two-tower + NeuMF, C=3"


def mean_scores(s, name):
    """Scores averaged over the seeds of one model; every row is a log-softmax or is turned into one."""
    runs = {r["seed"]: r for r in common.read_registry() if r["model"] == name and r["status"] == "executed"}
    P = np.mean([with_fallback(s, common.load_predictions(s, r["output_path"].split("/")[-1][:-4])) for r in runs.values()], 0)
    return P - np.log(np.exp(P).sum(1, keepdims=True)), " ".join(r["run_id"] for r in runs.values())


def solvency_guard(s):
    """Firms that must keep S2 first, read from the latest filing up to FY2023."""
    h = s.p[s.p.fiscal_year <= 2023].sort_values("fiscal_year")
    bad = (s.X[h.index, S2] >= 80) | h.negative_equity | h.thin_equity
    last = pd.Series(np.asarray(bad, bool), h.company_id).groupby(level=0).last()
    return pd.Series(s.company).map(last).fillna(False).to_numpy(bool)


def first_share(P):
    top = P >= P.max(1, keepdims=True) - 1e-12
    return (top / top.sum(1, keepdims=True)).mean(0)


def rerank(P, guard, cap):
    """Scores after the constraint. The returned flag says whether the cap is met."""
    lift = np.zeros_like(P)
    lift[guard, S2] = 1e3
    offset = np.zeros(P.shape[1])
    if cap >= 1:
        return P.copy(), offset, True                       # reference: no cap and no guard
    for _ in range(4000):
        share = first_share(P - offset + lift)
        if share.max() <= cap + 1e-9:
            return P - offset + lift, offset, True
        offset[share.argmax()] += STEP
    return P - offset + lift, offset, False


def evaluate(s, P, mask, guard, cap):
    Q, offset, met = rerank(P[mask], guard[mask], cap)
    a, b = (per_profile(s.Y[mask], x) for x in (Q, P[mask]))
    share, g = first_share(Q), guard[mask]
    changed = (Q.argmax(1) != P[mask].argmax(1)).mean()
    return Q, a["NDCG@3"], {"cap": cap, "cap_met": met, **{f"first_share_{k}": x for k, x in zip(common.S, share)}, "max_first_share": share.max(),
                            "guarded_firms": int(g.sum()), "guarded_with_S2_first": (Q[g].argmax(1) == S2).mean(), "first_advice_changed": changed,
                            "NDCG@3": a["NDCG@3"].mean(), "Recall@1": np.nanmean(a["Recall@1"]), "MRR@3": np.nanmean(a["MRR@3"]),
                            "offsets": " ".join(f"{x:.3f}" for x in offset), **paired(a["NDCG@3"] - b["NDCG@3"])}


def figure(d, cap):
    ink, main, soft = "#191919", "#257de0", "#f47230"
    plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 8, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(3.4, 2.5), dpi=300)
    for split, c, m in (("validation", soft, "s"), ("test", main, "o")):
        x = d[(d.split == split) & (d.cap_met)].sort_values("max_first_share")
        ax.plot(100 * x.max_first_share, x["NDCG@3"], marker=m, ms=4, lw=1.4, color=c, label="FY2024 (selection)" if split == "validation" else "FY2025 (test)")
        y = x[x.cap == cap]
        ax.plot(100 * y.max_first_share, y["NDCG@3"], marker=m, ms=9, mfc="none", mec=ink, mew=1.1, ls="")
    ax.set_xlabel("Largest share of firms with the same first advice (%)")
    ax.set_ylabel("NDCG@3")
    ax.grid(axis="y", lw=.4, color="#d9dce0")
    ax.legend(frameon=False, loc="lower right")
    ax.set_title(f"Circled: chosen cap of {cap:.0%}", fontsize=8, loc="left", color=ink)
    fig.tight_layout()
    path = common.RESULTS / "EXP05_accuracy_vs_constraint.png"
    fig.savefig(path)
    plt.close(fig)


def main():
    s = load_setup()
    P, ids = mean_scores(s, MAIN)
    guard, rows, chosen = solvency_guard(s), [], None
    for split, mask in (("validation", s.val), ("test", s.test)):
        for cap in CAPS:
            with common.start_run("EXP05", __file__, f"Cap {cap:.0%}, {split}" if cap < 1 else f"No constraint, {split}", {"cap": cap, "guard": cap < 1, "step": STEP, "base_runs": ids},
                                  scenario=SCENARIO["B"], notes="proposed experimental constraint, not the CP1 constraint") as run:
                Q, n, r = evaluate(s, P, mask, guard, cap)
                run["other_metrics"] = {k: round(float(v), 6) for k, v in r.items() if k not in ("offsets",)}
                lo, hi = bootstrap_ci(n)
                run["val_ndcg" if split == "validation" else "test_ndcg"] = round(float(n.mean()), 6)
                if split == "test":
                    run.update(test_ndcg_ci95_low=round(float(lo), 6), test_ndcg_ci95_high=round(float(hi), 6))
                run["output_path"] = "04_Results/EXP05_constraint_curve.csv"
            rows.append({"split": split, "run_id": run["run_id"], **r})
        if split == "validation":                           # the setting is chosen before the test year is scored
            v = pd.DataFrame(rows)
            ok = v[v.cap_met & (v.cap < 1) & (v.difference >= -MAX_LOSS)]
            chosen = float(ok.cap.min()) if len(ok) else 1.0
            truth = [(s.Y[m][np.isfinite(s.Y[m]).all(1)]) for m in (s.val, s.test)]
    d = pd.DataFrame(rows)
    d["chosen"] = d.cap == chosen
    common.save_csv(d, "EXP05_constraint_curve.csv")
    label = pd.DataFrame([{"split": n, **dict(zip(common.S, first_share(y)))} for n, y in zip(("validation", "test"), truth)])
    common.save_csv(label, "EXP05_label_first_share.csv")       # how often each strategy really is the largest need
    figure(d, chosen)
    print(label, "\n", d.drop(columns=["run_id", "offsets"]).round(4).to_string(), "\nchosen", chosen)


if __name__ == "__main__":
    main()
