"""What-if simulation: a static one-year pro forma recalculated by the unchanged engine.

Every lever is an accounting move that keeps assets = liabilities + equity. Results show what
the ratios WOULD be if the move happened. They are not forecasts and ignore market reaction,
transaction costs and lost income from sold assets."""
from __future__ import annotations

import copy

import numpy as np

from . import config as C
from .peers import indicators

NAN = float("nan")
LEVERS = {
    "equity_injection": "New equity in money units, used to repay liabilities (or kept as cash with keep_as_cash=true)",
    "debt_to_equity_conversion": "Liabilities converted into equity, money units",
    "asset_sale_repayment": "Assets sold at book value or cash on hand, used to repay liabilities, money units",
    "maturity_extension": "Short-term liabilities moved to long term, money units",
    "revenue_growth_pct": "Revenue change in percent; extra profit = extra revenue x incremental_margin",
    "cost_reduction": "Operating cost reduction per year before tax, money units",
    "finance_cost_reduction": "Finance expense reduction per year before tax, money units",
    "receivable_days_reduction": "Days taken off collection; released cash repays liabilities",
    "inventory_days_reduction": "Days taken off stock holding; released cash repays liabilities",
}
OPTIONS = {"incremental_margin": "Net profit per unit of extra revenue (default: current net margin, not below 0)",
           "tax_rate": f"Tax on extra profit (default {C.TAX_RATE:.0%}); not applied while the company stays in loss",
           "keep_as_cash": "Keep an equity injection as cash instead of repaying liabilities (default false)"}
PRESETS = {
    "equity_strengthening": {"label": "New equity worth 10% of liabilities, used for repayment", "scale": {"equity_injection": ("total_liabilities", .10)}},
    "deleveraging_from_assets": {"label": "Assets worth 5% of the balance sheet sold to repay liabilities", "scale": {"asset_sale_repayment": ("total_assets", .05)}},
    "cost_optimization": {"label": "Costs reduced by 2% of revenue", "scale": {"cost_reduction": ("revenue", .02)}},
    "combined_plan": {"label": "All three moves together", "scale": {"equity_injection": ("total_liabilities", .10),
                      "asset_sale_repayment": ("total_assets", .05), "cost_reduction": ("revenue", .02)}},
    "downside_margin": {"label": "Stress: costs rise by 3% of revenue", "scale": {"cost_reduction": ("revenue", -.03)}},
    "downside_revenue": {"label": "Stress: revenue falls 10% and half of the lost sales hit profit", "fixed": {"revenue_growth_pct": -10, "incremental_margin": .5}},
}
_NEEDED = ("total_liabilities", "equity", "total_assets", "net_income")


def _check(levers):
    bad = set(levers) - set(LEVERS) - set(OPTIONS)
    if bad:
        raise ValueError(f"Unknown levers: {sorted(bad)}. Accepted: {sorted(LEVERS)} and options {sorted(OPTIONS)}")
    for k, v in levers.items():
        if k == "keep_as_cash":
            if not isinstance(v, bool):
                raise ValueError("keep_as_cash must be true or false")
        elif isinstance(v, bool) or not isinstance(v, (int, float, np.number)) or not np.isfinite(v):
            raise ValueError(f"{k} must be a finite number")
    for k in ("equity_injection", "debt_to_equity_conversion", "asset_sale_repayment", "maturity_extension",
              "receivable_days_reduction", "inventory_days_reduction"):
        if levers.get(k, 0) < 0:
            raise ValueError(f"{k} cannot be negative")
    if levers.get("revenue_growth_pct", 0) <= -100:
        raise ValueError("revenue_growth_pct must stay above -100")
    if not 0 <= levers.get("tax_rate", C.TAX_RATE) < 1:
        raise ValueError("tax_rate must be between 0 and 1")
    if not -1 <= levers.get("incremental_margin", 0) <= 1:
        raise ValueError("incremental_margin must be a decimal between -1 and 1")


def apply_levers(row: dict, levers: dict) -> tuple[dict, list[str]]:
    """Return the pro forma statement row and the assumptions used."""
    _check(levers)
    x, notes = copy.deepcopy(row), []
    if not all(np.isfinite(x.get(k, NAN)) for k in _NEEDED):
        raise ValueError(f"Simulation needs amounts for: {', '.join(_NEEDED)}")
    it = x.setdefault("items", {}) or {}
    x["items"] = it
    has_mix = np.isfinite(x.get("short_term_liabilities", NAN) + x.get("long_term_liabilities", NAN))
    has_ca = "current_assets" in it
    g = lambda k: float(levers.get(k, 0) or 0)

    def repay(a, what):
        if a > x["total_liabilities"] * (1 + 1e-9):
            raise ValueError(f"{what} exceeds total liabilities")
        x["total_liabilities"] -= a
        if has_mix:                                       # short-term items are repaid first
            s = min(a, x["short_term_liabilities"])
            x["short_term_liabilities"] -= s
            x["long_term_liabilities"] -= a - s

    a = g("equity_injection")
    if a:
        x["equity"] += a
        if levers.get("keep_as_cash"):
            x["total_assets"] += a
            for k in ("current_assets", "cash"):
                if k in it:
                    it[k] += a
        else:
            repay(a, "equity_injection")
            notes.append("New equity repays liabilities, short-term items first.")
    a = g("debt_to_equity_conversion")
    if a:
        repay(a, "debt_to_equity_conversion")
        x["equity"] += a
    a = g("asset_sale_repayment")
    if a:
        if a >= x["total_assets"]:
            raise ValueError("asset_sale_repayment must be below total assets")
        repay(a, "asset_sale_repayment")
        x["total_assets"] -= a
        notes.append("Assets are sold at book value without a gain, loss or lost income; they are treated as non-current.")
    for lever, item, base in (("receivable_days_reduction", "trade_receivables", x.get("revenue", NAN)),
                              ("inventory_days_reduction", "inventories", it.get("cost_of_sales", NAN))):
        days = g(lever)
        if days:
            if item not in it or not base > 0:
                raise ValueError(f"{lever} needs {item} and {'revenue' if item == 'trade_receivables' else 'cost_of_sales'}")
            a = days * base / 365
            if a > it[item]:
                raise ValueError(f"{lever} is larger than the current {item} balance")
            repay(a, lever)
            it[item] -= a
            x["total_assets"] -= a
            if has_ca:
                it["current_assets"] -= a
            notes.append(f"{lever}: {a:,.0f} released and used for repayment.")
    a = g("maturity_extension")
    if a:
        if not has_mix or a > x["short_term_liabilities"]:
            raise ValueError("maturity_extension needs the short/long-term split and cannot exceed short-term liabilities")
        x["short_term_liabilities"] -= a
        x["long_term_liabilities"] += a
        notes.append("Maturity extension changes liquidity only; total liabilities, D/E and the ranking stay the same.")

    gain, growth = 0.0, g("revenue_growth_pct") / 100
    if growth:
        rev = x.get("revenue", NAN)
        if not rev > 0:
            raise ValueError("revenue_growth_pct needs positive revenue")
        m = levers.get("incremental_margin")
        if m is None:
            m = max(x["net_income"] / rev, 0.0)
            notes.append(f"Extra revenue earns the current net margin of {m:.1%} (floored at zero).")
        gain += growth * rev * m
        x["revenue"] = rev * (1 + growth)
        if "cost_of_sales" in it:
            it["cost_of_sales"] *= 1 + growth
    pre = g("cost_reduction") + g("finance_cost_reduction")
    if g("finance_cost_reduction") and "finance_expense" in it:
        if g("finance_cost_reduction") > it["finance_expense"]:
            raise ValueError("finance_cost_reduction exceeds the current finance expense")
        it["finance_expense"] -= g("finance_cost_reduction")
    if g("cost_reduction") and "operating_profit" in it:
        it["operating_profit"] += g("cost_reduction")
    if pre:
        tax = float(levers.get("tax_rate", C.TAX_RATE))
        before = x["net_income"] + gain
        if pre > 0:                                       # only the part that turns into profit is taxed
            taxed = max(0.0, min(pre, before + pre)) if before + pre > 0 else 0.0
            gain += pre - tax * taxed
            notes.append(f"Savings are taxed at {tax:.0%} once the result is positive.")
        else:
            gain += pre
            notes.append("Extra costs are applied without tax relief (conservative).")
    if gain:                                              # retained result, held as cash
        x["net_income"] += gain
        x["equity"] += gain
        x["total_assets"] += gain
        for k in ("current_assets", "cash"):
            if k in it:
                it[k] += gain
        notes.append("The change in profit is retained in equity and held as cash at year-end.")

    eq, ta, rev = x["equity"], x["total_assets"], x.get("revenue", NAN)
    if ta <= 0:
        raise ValueError("The scenario leaves no assets")
    x["negative_equity"] = bool(eq <= 0)
    x["thin_equity"] = bool(0 < eq < C.THIN_EQUITY_TO_ASSETS * ta)
    x["debt_to_equity"] = x["total_liabilities"] / eq if eq > 0 else NAN
    x["roa"] = x["net_income"] / ta
    ok = rev > 0 and rev >= C.MIN_REVENUE_TO_ASSETS * ta
    x["net_profit_margin"] = x["net_income"] / rev if ok else NAN
    x["asset_turnover"] = rev / ta if rev > 0 else NAN
    assert abs(ta - x["total_liabilities"] - eq) <= abs(row["total_assets"] - row["total_liabilities"] - row["equity"]) + 1e-6 * ta
    return x, notes


def preset_levers(name: str, row: dict) -> dict:
    p = PRESETS[name]
    return {**{k: f * row[b] for k, (b, f) in p.get("scale", {}).items()}, **p.get("fixed", {})}


def summary(result: dict, row: dict) -> dict:
    """The part of an engine result that a scenario table compares."""
    v = result["vulnerability"]
    return {"ratios": {**indicators(row), "net_income": row["net_income"], "equity": row["equity"],
                       "total_liabilities": row["total_liabilities"], "total_assets": row["total_assets"]},
            "vulnerability": {k: v[k] for k in v},
            "priorities": {r["strategy_id"]: {"level": r["priority_level"], "score": r["priority_score"], "rank": r["rank"]}
                           for r in result["recommendations"]}}
