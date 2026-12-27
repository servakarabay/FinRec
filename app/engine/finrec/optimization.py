"""Multi-objective trade-off search over three levers.

Minimise together
  f1  composite vulnerability after the plan (0-100)
  f2  capital effort: (new equity + release_weight x assets sold) / total assets
  f3  operating effort: improvement of the net margin in percentage points
The grid is enumerated completely, so the Pareto front is exact for the grid. It answers
"which combinations are not wasteful", not "which plan will work"."""
from __future__ import annotations

import numpy as np

from . import config as C
from .risk_assessment import band, composite

EQUITY_STEPS = np.array([0, .025, .05, .10, .15, .20, .30, .40])     # of total liabilities
ASSET_STEPS = np.array([0, .025, .05, .10])                         # of total assets
MARGIN_LEVELS = 7            # equal steps from zero to the largest allowed margin improvement
MARGIN_CAP = 10.0            # percentage points
RANK = {"Low": 0, "Moderate": 1, "High": 2}


def optimise(row, scorer, release_weight=0.5, max_equity=None, max_asset_share=0.10, max_margin_points=None, peer_q3_margin=np.nan) -> dict:
    tl, eq, ta, rev, ni = (float(row.get(k, np.nan)) for k in
                           ("total_liabilities", "equity", "total_assets", "revenue", "net_income"))
    if row["peer_class"] != "corporate":
        raise ValueError("Optimisation is available for non-financial companies only")
    if not np.isfinite([tl, eq, ta, rev, ni]).all() or rev <= 0 or ta <= 0 or tl <= 0:
        raise ValueError("Optimisation needs liabilities, equity, assets, positive revenue and net profit")
    if not 0 <= release_weight <= 1:
        raise ValueError("release_weight must be between 0 and 1")
    year, plans = int(row["fiscal_year"]), []
    bound = "user limit"
    if max_margin_points is None:            # nobody is asked to beat the best quarter of peers
        gap = 100 * (peer_q3_margin - ni / rev)
        max_margin_points = float(np.clip(gap, 0, MARGIN_CAP)) if np.isfinite(gap) else MARGIN_CAP
        bound = f"peer upper quartile margin, at most {MARGIN_CAP:g} points"
    margin = np.unique(np.linspace(0, max_margin_points / 100, MARGIN_LEVELS))
    for e in EQUITY_STEPS:
        for a in ASSET_STEPS[ASSET_STEPS <= max_asset_share + 1e-12]:
            inj, sale = e * tl, a * ta
            if inj + sale > tl or (max_equity is not None and inj > max_equity):
                continue
            for m in margin:
                n = ni + m * rev
                q = {"fiscal_year": year, "peer_class": "corporate", "asset_turnover": rev / (ta - sale + m * rev)}
                E, L, A = eq + inj + m * rev, tl - inj - sale, ta - sale + m * rev
                q.update(negative_equity=E <= 0, debt_to_equity=L / E if E > 0 else np.nan, roa=n / A,
                         net_profit_margin=n / rev if rev >= C.MIN_REVENUE_TO_ASSETS * A else np.nan)
                v = scorer.vulnerability(q)
                score, level = composite(v, q["negative_equity"])
                plans.append({"equity_injection": inj, "asset_sale_repayment": sale, "margin_improvement_points": 100 * m,
                              "composite_score": score, "composite_level": level,
                              **{f"{C.DIMENSION[s]}_level": band(v[s]) for s in C.STRATEGIES},
                              "debt_to_equity": q["debt_to_equity"], "net_profit_margin": q["net_profit_margin"], "roa": q["roa"],
                              "capital_effort": (inj + release_weight * sale) / ta, "operating_effort_points": 100 * m})
    F = np.array([[p["composite_score"], p["capital_effort"], p["operating_effort_points"]] for p in plans])
    ge = (F[:, None, :] >= F[None, :, :] - 1e-12).all(2) & (F[:, None, :] > F[None, :, :] + 1e-12).any(2)
    front = np.where(~ge.any(1))[0]
    span = np.ptp(F[front], axis=0)
    Z = (F - F[front].min(0)) / np.where(span > 0, span, 1)
    effort = Z[:, 1] + Z[:, 2]
    level = np.array([RANK[p["composite_level"]] for p in plans])
    pick = {}
    for name, r in (("moderate", 1), ("low", 0)):
        ok = np.where(level <= r)[0]
        pick[name] = int(ok[np.lexsort((F[ok, 0], effort[ok].round(9)))[0]]) if len(ok) else None
    knee = int(front[np.argmin(np.sqrt((Z[front] ** 2).sum(1)))])
    base = plans[0]
    reach = {k: "already reached" if RANK[base["composite_level"]] <= r else "reachable" if pick[k] is not None
             else "not reachable within the limits" for k, r in (("moderate", 1), ("low", 0))}
    def out(i):
        return None if i is None else {**plans[i], "pareto_efficient": bool(i in set(front.tolist()))}
    it = row.get("items") or {}
    debt = it.get("short_term_borrowings", np.nan) + it.get("long_term_borrowings", np.nan)
    for p in plans:                          # repaying more than the borrowings means paying off suppliers and others
        p["repayment_exceeds_borrowings"] = bool(p["equity_injection"] + p["asset_sale_repayment"] > debt * (1 + 1e-9)) if np.isfinite(debt) else None
    return {"baseline": base, "target_levels": reach,
            "limits": {"new_equity": "at most 40% of liabilities" + ("" if max_equity is None else f" and {max_equity:,.0f}"),
                       "asset_sales": f"at most {max_asset_share:.0%} of assets",
                       "margin_improvement_points": max_margin_points, "margin_limit_source": bound}, "plans_evaluated": len(plans), "pareto_front": [plans[i] for i in front[np.argsort(-F[front, 0])]],
            "balanced_plan": out(knee), "least_effort_to_moderate": out(pick["moderate"]) if base["composite_level"] == "High" else None,
            "least_effort_to_low": out(pick["low"]) if base["composite_level"] != "Low" else None,
            "assumptions": [f"Asset sales count {release_weight:g} as much as new equity in the capital effort (adjustable preference).",
                            "Capital and operating effort are scaled to the front and weighted equally when a single plan is picked.",
                            "New equity and asset sales repay liabilities at book value, without fees, gains or losses; extra profit is after tax, retained and held as cash.",
                            "The margin improvement is an after-tax target, so no tax rate is applied to it.",
                            "No interest saving is added for repaid debt: finance expense is not a measure of interest, and the rate is not in the data.",
                            "repayment_exceeds_borrowings marks plans that would also repay trade payables or other liabilities.",
                            "Feasibility of each amount is not assessed. This is a trade-off map, not a forecast."]}
