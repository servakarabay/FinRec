"""Strategy catalogue: the three original strategies with explicit decision rules.

Actions are analytical review steps triggered by conditions on the profile. They are not
independently validated interventions and carry no claim about financial outcomes."""
from __future__ import annotations

CATALOG = {
    "S2": {
        "name": "Reduce Debt",
        "primary_indicator": "Debt-to-Equity = total liabilities / total equity (year-end)",
        "supporting_indicators": ["equity sign and equity-to-assets", "net result (loss erodes equity)",
                                  "short-term share of liabilities (new-company input only)",
                                  "interest-bearing debt (optional new-company input)"],
        "high_suitability_when": "D/E lies in the worst 20% of the reference peers (V >= 80), or equity is zero or negative",
        "low_priority_when": "D/E is better than the reference median (V < 50)",
        "financial_reasoning": "A high ratio of liabilities to equity leaves a thin loss-absorbing buffer; losses raise it further because they reduce equity.",
        "urgency_rule": "Immediate review: equity <= 0, or High leverage together with a net loss. Near-term: High. Planned: Medium. Monitor: Low.",
        "limitations": "Total liabilities include trade payables, provisions, advances and deposits, so D/E is not interest-bearing leverage. Liquidity, maturity and debt-service capacity are reported separately and do not enter the score. For banks and finance companies, liabilities are operating funding and priority is capped at Medium.",
        "actions": [
            ("capital_restoration", "Equity restoration assessment", "Quantify the equity shortfall and obtain a legal assessment of the capital-loss provisions (Turkish Commercial Code, Art. 376)."),
            ("maturity", "Debt maturity review", "Short-term items are {st_share:.0%} of total liabilities; map the maturity profile against expected cash inflows."),
            ("maturity_data", "Obtain the liability breakdown", "Split total liabilities into interest-bearing debt, trade payables and other items, by maturity, before deciding on any deleveraging route."),
            ("financing_cost", "Financing cost assessment", "The company is loss-making and highly levered: isolate finance expenses to test how much of the loss they explain."),
            ("refinancing", "Refinancing options review", "The company is profitable: compare refinancing terms and the scope for deleveraging from retained earnings."),
            ("fin_debt", "Interest-bearing debt check", "Interest-bearing debt is {fin_share:.0%} of total liabilities; direct the review to {fin_focus}."),
            ("bank_capital", "Regulatory capital review", "Assess leverage with capital-adequacy and funding-mix data; D/E alone is not decision-useful for financial institutions."),
            ("structure", "Capital structure analysis", "Leverage is above the peer median but not extreme: set a target range before adding new liabilities."),
            ("monitor", "Monitor leverage", "No deleveraging action is indicated by D/E; track it annually."),
        ]},
    "S3": {
        "name": "Improve Profitability",
        "primary_indicator": "Net Profit Margin = net profit / revenue",
        "supporting_indicators": ["consecutive loss years", "asset turnover", "leverage band"],
        "high_suitability_when": "The company reports a net loss, or its margin is in the worst 20% of the reference peers (V >= 80)",
        "low_priority_when": "Margin is better than the reference median (V < 50)",
        "financial_reasoning": "A weak or negative margin means revenue does not cover total costs, including finance, tax and monetary items.",
        "urgency_rule": "Immediate review: loss in two or more consecutive years, or loss with High leverage. Near-term: High. Planned: Medium. Monitor: Low.",
        "limitations": "Net margin includes one-off, financing, tax and IAS 29 monetary gains or losses, so it is not an operating margin. It is not interpretable when revenue is near zero (investment entities) or for banks and insurers in this dataset.",
        "actions": [
            ("loss_decomposition", "Loss decomposition", "Separate operating, financing, tax and monetary-position items to locate the source of the loss."),
            ("persistent_loss", "Persistent-loss turnaround review", "Losses in {loss_streak} consecutive reported years: review the viability of loss-making lines."),
            ("cost", "Operating cost analysis", "Benchmark cost of sales and operating expenses to revenue against peers with a similar profile."),
            ("pricing", "Revenue and pricing assessment", "Assets generate sales at or above the peer median but little is retained: test pricing, product mix and discounts."),
            ("volume", "Revenue base assessment", "Asset turnover is also weak: check whether fixed costs are spread over too little revenue."),
            ("margin", "Profit margin improvement opportunities", "The company is profitable but below the peer median: prioritise the largest margin gaps by segment."),
            ("estimated", "Provide interpretable revenue data", "The margin could not be computed; this rating is estimated from similar companies and must be confirmed."),
            ("monitor", "Monitor margin", "No profitability intervention is indicated by the net margin; track it annually."),
        ]},
    "S4": {
        "name": "Improve Asset Efficiency",
        "primary_indicator": "ROA = net profit / year-end total assets",
        "supporting_indicators": ["asset turnover = revenue / total assets (DuPont: ROA = margin x turnover)"],
        "high_suitability_when": "ROA is negative or in the worst 20% of the reference peers (V >= 80); reinforced when asset turnover is also weak",
        "low_priority_when": "ROA is better than the reference median (V < 50); weakened when low ROA is explained by margin rather than turnover",
        "financial_reasoning": "A low return on assets shows that the asset base earns little profit. Asset turnover separates under-used assets from thin margins.",
        "urgency_rule": "Immediate review: High with weak asset turnover and a net loss. Near-term: High. Planned: Medium. Monitor: Low.",
        "limitations": "ROA is a return measure, not a turnover measure, and shares its numerator with net margin. IAS 29 restatement raises non-monetary assets. Year-end rather than average assets are used.",
        "actions": [
            ("asset_review", "Low-return asset review", "Rank asset groups by return and flag idle or non-core items."),
            ("utilization", "Asset utilization assessment", "Turnover is {turnover:.2f} against a peer median of {turnover_median:.2f}: check capacity use, receivables and inventory days."),
            ("margin_first", "Address margin before assets", "Turnover ({turnover:.2f}) is not the weak link (peer median {turnover_median:.2f}); low ROA is margin-driven, so treat this together with S3."),
            ("capital_allocation", "Capital allocation review", "Compare planned investments with the current return on assets before committing capital."),
            ("estimated", "Provide net profit and total assets", "ROA could not be computed; this rating is estimated from similar companies and must be confirmed."),
            ("monitor", "Monitor asset returns", "No asset-efficiency action is indicated by ROA; track it annually."),
        ]},
}


def select_actions(sid: str, level: str, ctx: dict) -> list[dict]:
    """Return the actions whose conditions hold for this profile."""
    c, keys = ctx, []
    if level == "Low":
        keys = ["monitor"]
    elif sid == "S2":
        if c["financial_institution"]:
            keys = ["bank_capital"]
        else:
            if c["negative_equity"]:
                keys.append("capital_restoration")
            if c["loss"] and c["bands"]["S2"] == "High":
                keys.append("financing_cost")
            elif c["loss"] is False:
                keys.append("refinancing")
            if c["bands"]["S2"] == "Moderate":
                keys.append("structure")
            keys.append("maturity" if c["st_share"] is not None else "maturity_data")
            if c["fin_share"] is not None:
                keys.append("fin_debt")
    elif sid == "S3":
        if c["estimated"].get("S3"):
            keys.append("estimated")
        if c["loss"]:
            keys.append("loss_decomposition")
            if c["loss_streak"] >= 2:
                keys.append("persistent_loss")
        elif not c["estimated"].get("S3"):
            keys.append("margin")
        if c["driver"] == "margin":
            keys.append("pricing")
        elif c["driver"] == "turnover":
            keys.append("volume")
        keys.append("cost")
    else:
        if c["estimated"].get("S4"):
            keys.append("estimated")
        if c["driver"] == "turnover":
            keys += ["utilization", "asset_review"]
        elif c["driver"] == "margin":
            keys.append("margin_first")
        else:
            keys.append("asset_review")
        keys.append("capital_allocation")
    lookup = {k: (t, d) for k, t, d in CATALOG[sid]["actions"]}
    return [{"action_id": f"{sid}.{k}", "title": lookup[k][0],
             "detail": lookup[k][1].format(**{x: (0 if v is None else v) for x, v in c.items()})}
            for k in keys]
