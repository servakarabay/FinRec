"""What-if simulation: a static one-year pro forma recalculated by the unchanged engine.

Every lever is an accounting move that keeps assets = liabilities + equity. Results show what
the ratios WOULD be if the move happened. They are not forecasts and ignore market reaction,
transaction costs and lost income from sold assets.

Finance expense is NOT read as interest: it also holds exchange losses, bank charges and discounts.
Repayment therefore saves nothing unless the caller states an interest_rate, and then only on the
part of the repayment that goes to borrowings."""
from __future__ import annotations

import copy

import numpy as np

from . import config as C
from .peers import indicators

NAN = float("nan")
LEVERS = {
    "equity_injection": "New equity in money units, used to repay liabilities (or kept as cash with keep_as_cash=true)",
    "debt_to_equity_conversion": "Liabilities converted into equity, money units",
    "asset_sale_repayment": "Cash from selling assets (or cash on hand), all used to repay liabilities, money units",
    "maturity_extension": "Short-term liabilities moved to long term, money units",
    "revenue_growth_pct": "Revenue change in percent; extra profit = extra revenue x incremental_margin",
    "cost_reduction": "Operating cost reduction per year before tax, money units",
    "finance_cost_reduction": "Reduction of finance expense per year before tax, e.g. from refinancing, money units",
    "receivable_days_reduction": "Days taken off collection; released cash repays liabilities",
    "inventory_days_reduction": "Days taken off stock holding; released cash repays liabilities",
}
OPTIONS = {"incremental_margin": "Net profit per unit of extra revenue (default: current net margin, not below 0)",
           "tax_rate": f"Tax on extra profit (default {C.TAX_RATE:.0%}); not applied while the company stays in loss",
           "keep_as_cash": "Keep an equity injection as cash instead of repaying liabilities (default false)",
           "interest_rate": "Yearly interest rate of the repaid borrowings, decimal. Not given: no interest saving is counted",
           "asset_sale_gain_pct": "Sale price above (+) or below (-) book value, percent of book value (default 0)"}
# topic -> what the calculation assumes when the user states nothing else; returned with every scenario
DEFAULTS = {
    "tax": f"Extra profit is taxed at the standard Turkish corporate rate of {C.TAX_RATE:.0%} once the result is positive. Tax-loss carry-forwards, "
           "incentives, reduced rates and the minimum corporate tax are not modelled. Extra costs and losses bring no tax relief.",
    "debt_repayment": "Repayment is at book value without early-repayment charges. Borrowings are repaid first (short-term, then long-term), then other "
                      "liabilities. When borrowings are unknown, short-term liabilities are repaid first.",
    "interest": "Finance expense is not treated as interest, because it also contains exchange losses and charges. No interest saving is counted "
                "unless interest_rate is given; a given rate counts for a full year. The IAS 29 monetary gain lost with repaid debt is ignored.",
    "asset_sale": "Assets are non-current, are sold at book value unless asset_sale_gain_pct is given, and all proceeds repay liabilities. "
                  "Income earned by the sold assets is not deducted. A gain is taxed; a loss brings no tax relief.",
    "equity_injection": "New equity is paid in cash, without issue costs, and repays liabilities unless keep_as_cash is true. It is not income.",
    "cash": "Extra after-tax profit is fully collected in the year, retained (no dividend) and held as cash. Receivables and inventories do not "
            "grow with revenue."}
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
    if not 0 <= levers.get("interest_rate", 0) <= 2:
        raise ValueError("interest_rate must be a decimal between 0 and 2 (0.45 = 45% a year)")
    if not -90 <= levers.get("asset_sale_gain_pct", 0) <= 1000:
        raise ValueError("asset_sale_gain_pct must be between -90 and 1000")
    if not -1 <= levers.get("incremental_margin", 0) <= 1:
        raise ValueError("incremental_margin must be a decimal between -1 and 1")


def apply_levers(row: dict, levers: dict) -> tuple[dict, list[str]]:
    """Return the pro forma statement row and the assumptions used."""
    x, notes, _ = run_levers(row, levers)
    return x, notes


def run_levers(row: dict, levers: dict) -> tuple[dict, list[str], dict]:
    """Pro forma row, notes on what was assumed, and the cash movements behind the result."""
    _check(levers)
    x, notes = copy.deepcopy(row), []
    if not all(np.isfinite(x.get(k, NAN)) for k in _NEEDED):
        raise ValueError(f"Simulation needs amounts for: {', '.join(_NEEDED)}")
    it = x.setdefault("items", {}) or {}
    x["items"] = it
    has_mix = np.isfinite(x.get("short_term_liabilities", NAN) + x.get("long_term_liabilities", NAN))
    has_ca = "current_assets" in it
    g = lambda k: float(levers.get(k, 0) or 0)
    debt = it.get("short_term_borrowings", NAN) + it.get("long_term_borrowings", NAN)
    cash = {"new_equity_received": 0.0, "asset_sale_proceeds": 0.0, "working_capital_released": 0.0, "liabilities_repaid": 0.0,
            "of_which_borrowings": 0.0 if np.isfinite(debt) else None, "liabilities_converted_without_cash": 0.0,
            "tax_on_extra_result": 0.0, "after_tax_profit_kept_as_cash": 0.0}

    def repay(a, what):
        if a > x["total_liabilities"] * (1 + 1e-9):
            raise ValueError(f"{what} exceeds total liabilities")
        x["total_liabilities"] -= a
        cash["liabilities_repaid"] += a
        left = a
        if np.isfinite(debt):                             # borrowings first, short-term before long-term
            for k, side in (("short_term_borrowings", "short_term_liabilities"), ("long_term_borrowings", "long_term_liabilities")):
                part = min(left, it[k], x[side] if has_mix else np.inf)
                it[k] -= part
                left -= part
                cash["of_which_borrowings"] += part
                if has_mix:
                    x[side] -= part
        if has_mix and left > 0:                          # then other liabilities, short-term first
            s = min(left, x["short_term_liabilities"])
            x["short_term_liabilities"] -= s
            x["long_term_liabilities"] -= left - s
            if "trade_payables" in it:
                it["trade_payables"] = min(it["trade_payables"], max(x["short_term_liabilities"] - it.get("short_term_borrowings", 0), 0))

    a = g("equity_injection")
    if a:
        x["equity"] += a
        cash["new_equity_received"] = a
        if levers.get("keep_as_cash"):
            x["total_assets"] += a
            for k in ("current_assets", "cash"):
                if k in it:
                    it[k] += a
        else:
            repay(a, "equity_injection")
            notes.append("New equity repays liabilities.")
    a = g("debt_to_equity_conversion")
    if a:
        repay(a, "debt_to_equity_conversion")
        x["equity"] += a
        cash["liabilities_repaid"] -= a                   # no cash changes hands
        cash["liabilities_converted_without_cash"] = a
    a = g("asset_sale_repayment")
    sale_result = 0.0
    if a:
        book = a / (1 + g("asset_sale_gain_pct") / 100)
        if book >= x["total_assets"]:
            raise ValueError("asset_sale_repayment must be below total assets")
        repay(a, "asset_sale_repayment")
        x["total_assets"] -= book
        x["equity"] += a - book
        x["net_income"] += a - book
        cash["asset_sale_proceeds"], sale_result = a, a - book
        notes.append(f"Assets with a book value of {book:,.0f} are sold for {a:,.0f}; they are treated as non-current and their income is not deducted.")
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
            cash["working_capital_released"] += a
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

    interest = 0.0
    repaid = cash["of_which_borrowings"] if np.isfinite(debt) else None
    if cash["liabilities_repaid"] + cash["liabilities_converted_without_cash"] > 0:
        if "interest_rate" not in levers:
            notes.append("No interest saving is counted for the repayment; give interest_rate to include one.")
        elif repaid is None:
            notes.append("interest_rate was not used: the company's borrowings are unknown, so the interest-bearing part of the repayment is unknown.")
        else:
            interest = g("interest_rate") * repaid
            notes.append(f"Interest of {interest:,.0f} is saved on {repaid:,.0f} of repaid borrowings for a full year at the stated rate of {g('interest_rate'):.1%}.")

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
    pre = g("cost_reduction") + g("finance_cost_reduction") + interest
    if g("finance_cost_reduction") and "finance_expense" in it and g("finance_cost_reduction") > it["finance_expense"]:
        raise ValueError("finance_cost_reduction exceeds the current finance expense")
    if g("finance_cost_reduction") > it.get("interest_expense", np.inf):
        notes.append("The finance cost reduction is larger than the reported interest part, so it also assumes lower exchange losses or charges.")
    for k in ("finance_expense", "interest_expense"):
        if k in it:
            it[k] = max(it[k] - g("finance_cost_reduction") - interest, 0.0)
    if g("cost_reduction") and "operating_profit" in it:
        it["operating_profit"] += g("cost_reduction")
    tax = float(levers.get("tax_rate", C.TAX_RATE))
    if sale_result > 0:                                   # tax is paid in cash; only the profit part is taxed
        due = tax * max(0.0, min(sale_result, x["net_income"]))
        for k in ("net_income", "equity", "total_assets"):
            x[k] -= due
        for k in ("current_assets", "cash"):
            if k in it:
                it[k] -= due
        cash["tax_on_extra_result"] += due
    if pre:
        before = x["net_income"] + gain
        if pre > 0:                                       # only the part that turns into profit is taxed
            taxed = max(0.0, min(pre, before + pre)) if before + pre > 0 else 0.0
            gain += pre - tax * taxed
            cash["tax_on_extra_result"] += tax * taxed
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
        cash["after_tax_profit_kept_as_cash"] = gain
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
    return x, notes, cash


def assumptions(levers: dict) -> list[dict]:
    """Every standing assumption, with the value the user changed where there is one."""
    own = {"tax": ("tax_rate",), "interest": ("interest_rate",), "asset_sale": ("asset_sale_gain_pct",),
           "equity_injection": ("keep_as_cash",), "cash": ("incremental_margin",)}
    return [{"topic": k, "assumption": v, "set_by_user": {o: levers[o] for o in own.get(k, ()) if o in levers}} for k, v in DEFAULTS.items()]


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
