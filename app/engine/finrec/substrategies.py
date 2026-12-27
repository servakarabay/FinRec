"""Second layer: technical sub-strategies under the three rated strategies.

relevance = min(parent priority, 100) x share of observable signals that point to the need
Status: Recommended (>= 50), Consider (>= 25), Not indicated, Conditional (a feasibility gate
fails), Data needed (required statement lines are missing).

These are transparent rules on accounting identities and peer medians. They carry no rating,
were not part of the model evaluation, and no accuracy or benefit is claimed for them."""
from __future__ import annotations

import numpy as np

from . import config as C
from .peers import indicators

NAN = float("nan")
BULK = "bulk dataset (six statement amounts)"
LINES = "KAP statement lines (verified filings or user input)"
_BORROW = ["short_term_borrowings", "long_term_borrowings"]

SUBCATALOG = {
    "S2.1": dict(name="Debt maturity restructuring", parent="S2", data_support=BULK,
                 required=["short_term_liabilities", "long_term_liabilities"],
                 indicators=["short-term liabilities / total liabilities", "current ratio when available"],
                 rule="short-term share above the peer median, or current ratio < 1",
                 quantity="amount to extend = short-term liabilities - peer median share x total liabilities",
                 rationale="Moving repayments to later years lowers near-term cash pressure. Total liabilities and D/E do not change.",
                 outside_data=["contractual repayment schedule", "covenants and lender consent"]),
    "S2.2": dict(name="Refinancing", parent="S2", data_support=LINES,
                 required=[*_BORROW, "finance_expense", "operating_profit"],
                 indicators=["borrowings / total liabilities", "operating profit / finance expense", "finance expense / borrowings"],
                 rule="borrowings >= 30% of liabilities, and interest cover < 1.5",
                 quantity="one percentage point lower cost = 1% x total borrowings per year",
                 rationale="Replacing expensive borrowings lowers the annual charge without changing the amount owed.",
                 outside_data=["current market offers", "currency and collateral terms"]),
    "S2.3": dict(name="Capital structure optimization", parent="S2", data_support=BULK,
                 required=["equity", "debt_to_equity"],
                 indicators=["Debt-to-Equity against sector peers", "equity / assets"],
                 rule="D/E above the peer median, or equity / assets below it",
                 quantity="liabilities to repay = total liabilities - peer median D/E x equity",
                 rationale="Setting a target D/E and repaying from earnings or asset sales restores the loss-absorbing buffer.",
                 outside_data=["interest-bearing part of liabilities", "assets that can be sold"]),
    "S2.4": dict(name="Equity strengthening", parent="S2", data_support=BULK,
                 required=["equity", "total_assets"],
                 indicators=["equity sign", "equity / assets", "net result"],
                 rule="equity <= 0 or < 1% of assets; otherwise High leverage, equity ratio below the peer median, and a net loss",
                 quantity="new equity used for repayment = (total liabilities - peer median D/E x equity) / (1 + peer median D/E)",
                 rationale="New capital raises equity and, if used for repayment, lowers liabilities by the same amount.",
                 outside_data=["shareholder capacity", "legal status under Turkish Commercial Code Art. 376"]),
    "S3.1": dict(name="Operating cost optimization", parent="S3", data_support=BULK + "; sharper with gross and operating profit",
                 required=["revenue", "net_income"],
                 indicators=["net profit margin", "asset turnover", "operating profit"],
                 rule="margin below the peer median while turnover is at or above it, or an operating loss",
                 quantity="cost reduction = (peer median margin - margin) x revenue, before tax effects",
                 rationale="Sales volume is adequate but too little is retained, which points to costs rather than demand.",
                 outside_data=["cost breakdown by function"]),
    "S3.2": dict(name="Revenue growth", parent="S3", data_support=BULK,
                 required=["revenue", "total_assets"],
                 indicators=["asset turnover against peers", "change in asset turnover"],
                 rule="turnover below the peer median, or falling by 10% or more in a comparable year",
                 quantity="revenue gap = peer median turnover x assets - revenue",
                 rationale="The asset base produces less revenue than at peers, so fixed costs are spread over too few sales.",
                 outside_data=["market demand", "order book", "unit margins"]),
    "S3.3": dict(name="Financing cost reduction", parent="S3", data_support=LINES,
                 required=["finance_expense", "operating_profit"],
                 indicators=["operating profit / finance expense", "finance expense / revenue"],
                 rule="interest cover < 1.5, or a net loss despite an operating profit",
                 quantity="finance expense must fall to operating profit / 1.5 to reach a cover of 1.5",
                 rationale="The operating business earns a profit that finance expense absorbs.",
                 outside_data=["split of finance expense into interest and exchange losses"]),
    "S4.1": dict(name="Working capital optimization", parent="S4", data_support=LINES,
                 required=["trade_receivables", "inventories", "trade_payables", "revenue", "cost_of_sales"],
                 indicators=["cash conversion cycle = DSO + DIO - DPO", "operating cash flow", "net trade working capital / revenue"],
                 rule="cash conversion cycle longer than last year, negative operating cash flow, or trade working capital >= 20% of assets",
                 quantity="one day of the cycle = revenue / 365",
                 rationale="Cash tied up between paying suppliers and collecting from customers must be financed.",
                 outside_data=["sector payment terms"]),
    "S4.2": dict(name="Receivables management", parent="S4", data_support=LINES,
                 required=["trade_receivables", "revenue"],
                 indicators=["DSO = trade receivables / revenue x 365", "receivables / assets"],
                 rule="receivables >= 20% of assets, or DSO longer than last year",
                 quantity="cash released by 10 days = revenue / 365 x 10",
                 rationale="Faster collection releases cash without new borrowing.",
                 outside_data=["ageing of receivables", "customer concentration"]),
    "S4.3": dict(name="Inventory management", parent="S4", data_support=LINES,
                 required=["inventories", "cost_of_sales"],
                 indicators=["DIO = inventories / cost of sales x 365", "inventories / assets"],
                 rule="inventories >= 20% of assets, or DIO longer than last year",
                 quantity="cash released by 10 days = cost of sales / 365 x 10",
                 rationale="Slow-moving stock ties up assets and carries storage and write-down cost.",
                 outside_data=["stock ageing", "seasonality of purchases"]),
    "S4.4": dict(name="Asset utilization", parent="S4", data_support=BULK,
                 required=["revenue", "total_assets"],
                 indicators=["asset turnover against sector peers", "ROA"],
                 rule="turnover below the peer median, and in the weakest third of peers",
                 quantity="asset excess = assets - revenue / peer median turnover",
                 rationale="Low return comes from idle or oversized assets rather than from the margin (DuPont split).",
                 outside_data=["capacity use", "list of non-operating assets"]),
}


def working_capital_days(row) -> dict:
    it, rev = row.get("items") or {}, row.get("revenue", NAN)
    g = lambda k: it.get(k, NAN)
    div = lambda a, b: a / b * 365 if b > 0 else NAN
    d = {"dso": div(g("trade_receivables"), rev), "dio": div(g("inventories"), g("cost_of_sales")),
         "dpo": div(g("trade_payables"), g("cost_of_sales"))}
    d["cash_conversion_cycle"] = d["dso"] + d["dio"] - d["dpo"]
    return d


def _money(x):
    return f"{x:,.0f}"


class _Facts:
    """Everything the rules may look at, with NaN for anything not observed."""

    def __init__(self, row, prev, peers, result, exclude):
        self.row, self.prev = row, prev
        self.it = row.get("items") or {}
        self.ind = indicators(row)
        self.v = {x["strategy_id"]: x for x in result["recommendations"]}
        self.comparable = prev is not None and not (row["peer_class"] == "corporate" and
                                                    row["fiscal_year"] - 1 < C.IAS29_START <= row["fiscal_year"])
        self.med, self.pct, self.scope = {}, {}, {}
        for x in peers.compare(row, exclude)["indicators"]:
            self.med[x["indicator"]], self.pct[x["indicator"]] = x["peer_median"], x["adverse_percentile"]
            self.scope[x["indicator"]] = x
        for k in ("debt_to_equity", "net_profit_margin", "asset_turnover"):    # median also when own value is missing
            if k not in self.med:
                b = peers.benchmark(k, row.get("sector_group"), row["fiscal_year"], row["peer_class"], exclude)
                self.med[k] = float(np.median(b["values"])) if b else NAN
        self.days, self.prev_days = working_capital_days(row), working_capital_days(prev) if prev else {}

    def get(self, k):
        x = self.it.get(k, self.row.get(k, NAN))
        return NAN if x is None else x


def _rules(f: _Facts) -> dict:
    """sub-strategy -> (signals, feasibility gates, quantity text). None means not observable."""
    g, ind, med = f.get, f.ind, lambda k: f.med.get(k, NAN)
    fin = np.isfinite
    test = lambda ok, *need: bool(ok) if all(fin(x) for x in need) else None
    st, tl, eq, ta, rev, ni = (g(k) for k in ("short_term_liabilities", "total_liabilities", "equity",
                                              "total_assets", "revenue", "net_income"))
    ca, op, fe, cfo = (g(k) for k in ("current_assets", "operating_profit", "finance_expense", "operating_cash_flow"))
    debt = g("short_term_borrowings") + g("long_term_borrowings")
    tr, inv, tp, cogs = (g(k) for k in ("trade_receivables", "inventories", "trade_payables", "cost_of_sales"))
    t_de, t_npm, t_at, t_st = med("debt_to_equity"), med("net_profit_margin"), med("asset_turnover"), med("short_term_share")
    turn, npm = ind["asset_turnover"], ind["net_profit_margin"]
    neg = bool(f.row["negative_equity"])
    loss = ni < 0 if fin(ni) else (ind["roa"] < 0 if fin(ind["roa"]) else npm < 0 if fin(npm) else None)
    cover = op / fe if fe > 0 else NAN
    pt = (f.prev or {}).get("asset_turnover", NAN) if f.comparable else NAN
    longer = lambda k: test(f.days[k] > f.prev_days.get(k, NAN), f.days[k], f.prev_days.get(k, NAN)) if f.comparable else None
    gap_de = tl - t_de * eq
    extend = st - t_st * tl
    R = {}
    R["S2.1"] = ([("Short-term share of liabilities is above the peer median", ind["short_term_share"], t_st,
                   test(ind["short_term_share"] > t_st, ind["short_term_share"], t_st)),
                  ("Current ratio is below 1", ca / st if st > 0 else NAN, 1.0, test(ca < st, ca, st))],
                 [("Equity is positive, so lenders have a buffer", not neg)],
                 f"Extending {_money(extend)} would bring the short-term share to the peer median of {t_st:.0%}." if extend > 0 else None)
    R["S2.2"] = ([("Borrowings are at least 30% of liabilities", debt / tl if tl > 0 else NAN, C.BORROWING_SHARE_MIN,
                   test(debt >= C.BORROWING_SHARE_MIN * tl, debt, tl)),
                  ("Interest cover is below 1.5", cover, C.INTEREST_COVER_MIN, test(cover < C.INTEREST_COVER_MIN, cover))],
                 [("Operating profit is positive", test(op > 0, op)), ("Equity is positive", not neg)],
                 f"Each percentage point of lower cost saves about {_money(0.01 * debt)} a year before tax; finance expense equals {fe / debt:.0%} of year-end borrowings."
                 if debt > 0 and fin(fe) else None)
    R["S2.3"] = ([("Debt-to-Equity is above the peer median", ind["debt_to_equity"], t_de,
                   test(ind["debt_to_equity"] > t_de, ind["debt_to_equity"], t_de)),
                  ("Equity / assets is below the peer median", ind["equity_ratio"], med("equity_ratio"),
                   test(ind["equity_ratio"] < med("equity_ratio"), ind["equity_ratio"], med("equity_ratio")))],
                 [("Equity is positive", not neg), ("The company earns a profit that can fund repayment", None if loss is None else not loss)],
                 f"Reaching the peer median D/E of {t_de:.2f} at constant equity means {_money(gap_de)} less liabilities"
                 + (f", about {gap_de / ni:.1f} times current net profit." if ni > 0 else ".") if gap_de > 0 and eq > 0 else None)
    thin = neg or bool(f.row.get("thin_equity"))
    inject = gap_de / (1 + t_de)
    R["S2.4"] = ([("Equity is zero, negative or below 1% of assets", ind["equity_ratio"], C.THIN_EQUITY_TO_ASSETS, True)] if thin else
                 [("Leverage is in the High band", f.v["S2"]["vulnerability_score"] or NAN, C.HIGH_CUT, f.v["S2"]["vulnerability_level"] == "High"),
                  ("Equity / assets is below the peer median", ind["equity_ratio"], med("equity_ratio"),
                   test(ind["equity_ratio"] < med("equity_ratio"), ind["equity_ratio"], med("equity_ratio"))),
                  ("A net loss is reducing equity", ni, 0.0, None if loss is None else bool(loss))],
                 [], f"New equity of {_money(inject)} used for repayment would bring D/E to the peer median of {t_de:.2f}." if inject > 0 else None)
    cost_gap = (t_npm - npm) * rev
    R["S3.1"] = ([("Net margin is below the peer median", npm, t_npm, test(npm < t_npm, npm, t_npm)),
                  ("Asset turnover is at or above the peer median, so demand is not the weak link", turn, t_at, test(turn >= t_at, turn, t_at)),
                  ("The operating result is negative", op, 0.0, test(op < 0, op))],
                 [("Revenue is large enough to interpret a margin", bool(fin(npm)))],
                 f"Closing the margin gap to the peer median of {t_npm:.1%} equals {_money(cost_gap)}, or {cost_gap / (rev - ni):.1%} of total net costs."
                 if cost_gap > 0 and rev - ni > 0 else None)
    rev_gap = t_at * ta - rev
    R["S3.2"] = ([("Asset turnover is below the peer median", turn, t_at, test(turn < t_at, turn, t_at)),
                  ("Asset turnover fell by at least 10% from last year", turn, 0.9 * pt, test(turn <= 0.9 * pt, turn, pt))],
                 [("Added sales would contribute a margin", test(g("gross_profit") > 0, g("gross_profit")) if fin(g("gross_profit"))
                   else (True if npm > 0 else None))],
                 f"Peer median turnover of {t_at:.2f} on the current assets corresponds to {_money(rev_gap)} more revenue." if rev_gap > 0 else None)
    fe_cut = fe - op / C.INTEREST_COVER_MIN
    R["S3.3"] = ([("Interest cover is below 1.5", cover, C.INTEREST_COVER_MIN, test(cover < C.INTEREST_COVER_MIN, cover)),
                  ("Net loss despite an operating profit", ni, 0.0, test(ni < 0 < op, ni, op))],
                 [("Operating profit is positive", test(op > 0, op))],
                 f"Finance expense would have to fall by {_money(fe_cut)} ({fe_cut / fe:.0%}) for operating profit to cover it 1.5 times." if op > 0 and fe_cut > 0 else None)
    nwc = tr + inv - tp
    ccc = f.days["cash_conversion_cycle"]
    R["S4.1"] = ([("Trade working capital is at least 20% of assets", nwc / ta if ta > 0 else NAN, C.ITEM_SHARE_MIN, test(nwc >= C.ITEM_SHARE_MIN * ta, nwc, ta)),
                  ("Operating cash flow is negative", cfo, 0.0, test(cfo < 0, cfo)),
                  ("Cash conversion cycle is longer than last year", ccc, f.prev_days.get("cash_conversion_cycle", NAN), longer("cash_conversion_cycle"))],
                 [], f"The cycle is {ccc:.0f} days; each day ties up about {_money(rev / 365)}." if fin(ccc) else None)
    R["S4.2"] = ([("Receivables are at least 20% of assets", tr / ta if ta > 0 else NAN, C.ITEM_SHARE_MIN, test(tr >= C.ITEM_SHARE_MIN * ta, tr, ta)),
                  ("Collection period is longer than last year", f.days["dso"], f.prev_days.get("dso", NAN), longer("dso"))],
                 [], f"Customers pay after {f.days['dso']:.0f} days on average; collecting 10 days earlier releases about {_money(rev / 36.5)}." if fin(f.days["dso"]) else None)
    R["S4.3"] = ([("Inventories are at least 20% of assets", inv / ta if ta > 0 else NAN, C.ITEM_SHARE_MIN, test(inv >= C.ITEM_SHARE_MIN * ta, inv, ta)),
                  ("Holding period is longer than last year", f.days["dio"], f.prev_days.get("dio", NAN), longer("dio"))],
                 [("The company carries inventory", test(inv > 0, inv))],
                 f"Stock is held for {f.days['dio']:.0f} days on average; 10 days less releases about {_money(cogs / 36.5)}." if fin(f.days["dio"]) else None)
    excess = ta - rev / t_at if t_at > 0 else NAN
    R["S4.4"] = ([("Asset turnover is below the peer median", turn, t_at, test(turn < t_at, turn, t_at)),
                  ("Asset turnover is in the weakest third of peers", f.pct.get("asset_turnover", NAN), C.DRIVER_HIGH,
                   test(f.pct.get("asset_turnover", NAN) >= C.DRIVER_HIGH, f.pct.get("asset_turnover", NAN)))],
                 [("Revenue is large enough to interpret turnover", bool(fin(turn)))],
                 f"At the peer median turnover, current revenue would need {_money(excess)} less assets ({excess / ta:.0%})." if excess > 0 else None)
    return R


def evaluate(row, prev, peers, result, exclude=None) -> dict:
    if row["peer_class"] != "corporate":
        return {"status": "not_applicable", "items": [], "top": [],
                "note": "Sub-strategy rules use non-financial statement lines and are not applied to banks, finance companies, insurers or sukuk vehicles."}
    f = _Facts(row, prev, peers, result, exclude)
    out = []
    for sid, (signals, gates, quantity) in _rules(f).items():
        c, parent = SUBCATALOG[sid], f.v[SUBCATALOG[sid]["parent"]]
        missing = [k for k in c["required"] if not np.isfinite(f.get(k))]
        if sid == "S2.3" and row["negative_equity"]:
            missing = []
        known = [s for s in signals if s[3] is not None]
        support = sum(s[3] for s in known) / len(known) if known else NAN
        if sid == "S3.1" and known and not (signals[0][3] or signals[2][3]):
            support = 0.0                   # adequate turnover alone is not a cost problem
        prio = parent["priority_score"]
        rel = min(prio, 100) * support if prio is not None and known else NAN
        failed = [n for n, ok in gates if ok is False]
        if missing or not np.isfinite(rel):
            status = "Data needed" if missing else "Not assessed"
        elif parent["priority_level"] == "Low" or rel < C.CONSIDER_CUT:
            status = "Not indicated"
        elif failed:
            status = "Conditional"
        else:
            status = "Recommended" if rel >= C.RELEVANT_CUT else "Consider"
        coverage = len(known) / len(signals)
        conf = "Low" if missing or parent["suitability_basis"] == "model_estimate" or not known else \
            "High" if coverage == 1 and all(ok is not None for _, ok in gates) else "Medium"
        out.append({
            "sub_strategy_id": sid, "name": c["name"], "parent_strategy": c["parent"], "parent_priority": parent["priority_level"],
            "status": status, "relevance": rel if status not in ("Data needed", "Not assessed") else None,
            "evidence_confidence": conf, "signals_met": int(sum(s[3] for s in known)), "signals_observed": len(known), "signals_total": len(signals),
            "signals": [{"description": n, "company": x, "benchmark": b, "met": ok} for n, x, b, ok in signals],
            "feasibility_conditions": [{"condition": n, "met": ok} for n, ok in gates],
            "blocked_by": failed, "quantified_gap": quantity if status in ("Recommended", "Consider", "Conditional") else None,
            "rationale": c["rationale"], "rule": c["rule"], "data_support": c["data_support"],
            "missing_fields": missing, "needs_outside_kap": c["outside_data"]})
    order = {"Recommended": 0, "Consider": 1, "Conditional": 2, "Data needed": 3, "Not assessed": 4, "Not indicated": 5}
    out.sort(key=lambda x: (order[x["status"]], -(x["relevance"] or 0), x["sub_strategy_id"]))
    usable = [x for x in out if x["status"] in ("Recommended", "Consider")]
    for x in out:
        x["alternatives"] = [{"sub_strategy_id": y["sub_strategy_id"], "name": y["name"], "status": y["status"]} for y in out
                             if y is not x and y["parent_strategy"] == x["parent_strategy"] and y["status"] in ("Recommended", "Consider", "Conditional")] \
            if x["status"] in ("Recommended", "Consider", "Conditional") else []
    return {"status": "assessed", "items": out, "top": [x["sub_strategy_id"] for x in usable[:3]],
            "working_capital_days": f.days if any(np.isfinite(v) for v in f.days.values()) else None,
            "note": "Rule-based layer without ratings or outcome labels; its accuracy has not been evaluated. Amounts are arithmetic gaps, not forecasts."}
