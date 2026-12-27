"""Contemporary peer comparison and multi-year trends.

This is evidence shown next to the scores. It never changes the vulnerability score or the
ranking, whose reference stays frozen at 2020-2023."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

NAN = float("nan")
# indicator -> +1 when a higher value is more adverse
SIGN = {"debt_to_equity": 1, "net_profit_margin": -1, "roa": -1, "asset_turnover": -1,
        "short_term_share": 1, "short_term_liabilities_to_assets": 1, "equity_ratio": -1,
        "current_ratio": -1, "quick_ratio": -1, "operating_margin": -1, "borrowings_to_assets": 1, "dso": 1, "dio": 1,
        "cash_conversion_cycle": 1, "operating_cash_flow_to_assets": -1}
LABEL = {"debt_to_equity": "Debt-to-Equity", "net_profit_margin": "Net profit margin", "roa": "Return on assets",
         "asset_turnover": "Asset turnover", "short_term_share": "Short-term share of liabilities",
         "short_term_liabilities_to_assets": "Short-term liabilities / assets", "equity_ratio": "Equity / assets",
         "current_ratio": "Current ratio", "quick_ratio": "Quick ratio", "operating_margin": "Operating margin",
         "borrowings_to_assets": "Borrowings / assets", "dso": "Collection period (days)", "dio": "Inventory period (days)",
         "cash_conversion_cycle": "Cash conversion cycle (days)", "operating_cash_flow_to_assets": "Operating cash flow / assets"}
PERCENT = {"net_profit_margin", "roa", "short_term_share", "short_term_liabilities_to_assets", "equity_ratio", "operating_margin",
           "borrowings_to_assets", "operating_cash_flow_to_assets"}


def indicators(row) -> dict:
    g = lambda k: row.get(k, NAN) if row.get(k) is not None else NAN
    st, lt, ta = g("short_term_liabilities"), g("long_term_liabilities"), g("total_assets")
    out = {k: g(k) for k in ("debt_to_equity", "net_profit_margin", "roa", "asset_turnover")}
    out["short_term_share"] = st / (st + lt) if st + lt > 0 else NAN
    out["short_term_liabilities_to_assets"] = st / ta if ta > 0 else NAN
    out["equity_ratio"] = g("equity") / ta if ta > 0 else NAN
    it, rev = row.get("items") or {}, g("revenue")
    i = lambda k: it.get(k, NAN)
    div = lambda a, b: a / b if b > 0 else NAN
    usable = rev > 0 and not rev < C.MIN_REVENUE_TO_ASSETS * ta       # days on near-zero revenue mean nothing
    out["current_ratio"], out["quick_ratio"] = div(i("current_assets"), st), div(i("current_assets") - i("inventories"), st)
    out["operating_margin"] = i("operating_profit") / rev if usable else NAN
    out["borrowings_to_assets"] = div(i("short_term_borrowings") + i("long_term_borrowings"), ta)
    d = working_capital_days(row) if usable else {}
    out.update({k: d.get(k, NAN) for k in ("dso", "dio", "cash_conversion_cycle")})
    out["operating_cash_flow_to_assets"] = div(i("operating_cash_flow"), ta)
    return out


def working_capital_days(row) -> dict:
    """Year-end balances over the year's flow. DPO uses cost of sales because purchases are not reported.
    Periods above MAX_DAYS (projects, near-zero sales) are left out instead of being shown as days."""
    it, rev = row.get("items") or {}, row.get("revenue", NAN)
    g = lambda k: it.get(k, NAN)
    div = lambda a, b: a / b * 365 if b > 0 else NAN
    d = {"dso": div(g("trade_receivables"), rev), "dio": div(g("inventories"), g("cost_of_sales")),
         "dpo": div(g("trade_payables"), g("cost_of_sales"))}
    d = {k: x if x <= C.MAX_DAYS else NAN for k, x in d.items()}
    d["cash_conversion_cycle"] = d["dso"] + d["dio"] - d["dpo"]
    return d


class PeerBenchmark:
    """Same sector group and same fiscal year; all non-financial companies when the group is small."""

    def __init__(self, profiles: pd.DataFrame, V: pd.DataFrame, items=None):
        """items: user_id -> statement lines in the unit of the profiles; companies without lines simply do not count."""
        items = items or {}
        d = pd.DataFrame([indicators({**r, "items": items.get(r["user_id"])}) for r in profiles.to_dict("records")], index=profiles.index)
        self.p = pd.concat([profiles[["company_id", "company_name", "ticker", "fiscal_year", "peer_class",
                                      "sector_group", "negative_equity"]], d,
                            V[["S2", "S3", "S4"]].add_prefix("V_")], axis=1)
        self.years = sorted(self.p.fiscal_year.unique())
        self.sectors = sorted(self.p[self.p.peer_class == "corporate"].sector_group.dropna().unique())
        self._cache = {}

    def group(self, sector, year, peer_class):
        year = int(min(max(year, self.years[0]), self.years[-1]))
        key = (sector, year, peer_class)
        if key not in self._cache:
            q = self.p[(self.p.fiscal_year == year) & (self.p.peer_class == peer_class)]
            g = q[q.sector_group == sector] if peer_class == "corporate" and isinstance(sector, str) else q.iloc[:0]
            self._cache[key] = (g, q, year)
        return self._cache[key]

    def benchmark(self, ind, sector, year, peer_class, exclude=None) -> dict | None:
        g, q, y = self.group(sector, year, peer_class)
        for frame, scope in ((g, "sector"), (q, "all_non_financial" if peer_class == "corporate" else peer_class)):
            v = frame.loc[frame.company_id != exclude, ind].dropna()
            if len(v) >= C.MIN_SECTOR_PEERS:
                return {"scope": scope, "group": sector if scope == "sector" else scope.replace("_", " "),
                        "fiscal_year": y, "n": int(len(v)), "values": np.sort(v.to_numpy())}
        return None

    def compare(self, row, exclude=None) -> dict:
        ind, rows = indicators(row), []
        for k, x in ind.items():
            b = self.benchmark(k, row.get("sector_group"), row["fiscal_year"], row["peer_class"], exclude)
            if b is None or not np.isfinite(x):
                continue
            v = b["values"]
            pct = 100 * (np.searchsorted(v, x, "left") + np.searchsorted(v, x, "right")) / 2 / len(v)
            pct = pct if SIGN[k] > 0 else 100 - pct
            q1, med, q3 = np.quantile(v, [.25, .5, .75])
            rows.append({"indicator": k, "label": LABEL[k], "company": x, "peer_median": med, "peer_q1": q1,
                         "peer_q3": q3, "adverse_percentile": pct,
                         "position": "weaker" if pct >= 75 else "stronger" if pct <= 25 else "typical",
                         "scope": b["scope"], "peer_group": b["group"], "n_peers": b["n"], "fiscal_year": b["fiscal_year"]})
        return {"sector_group": row.get("sector_group") if isinstance(row.get("sector_group"), str) else None,
                "sector_source": row.get("sector_source") if isinstance(row.get("sector_source"), str) else
                ("user_input" if isinstance(row.get("sector_group"), str) else "unknown"),
                "indicators": rows,
                "note": "Context only: percentiles use companies of the same fiscal year and do not change the ranking."}

    def closest(self, row, v, exclude=None, k=5) -> list[dict]:
        """Same-sector, same-year companies with the most similar vulnerability pattern."""
        g, _, _ = self.group(row.get("sector_group"), row["fiscal_year"], row["peer_class"])
        x = np.array([v[s] for s in ("S2", "S3", "S4")])
        use = np.isfinite(x)
        g = g[(g.company_id != exclude) & g[["V_S2", "V_S3", "V_S4"]].notna().all(axis=1)]
        if use.sum() < 2 or not len(g):
            return []
        d = np.sqrt(((g[["V_S2", "V_S3", "V_S4"]].to_numpy()[:, use] - x[use]) ** 2).mean(1))
        o = np.argsort(d, kind="stable")[:k]
        return [{"company_id": r.company_id, "company_name": r.company_name, "ticker": r.ticker if isinstance(r.ticker, str) else None,
                 "fiscal_year": int(r.fiscal_year), "distance": float(d[i]), "debt_to_equity": r.debt_to_equity,
                 "net_profit_margin": r.net_profit_margin, "roa": r.roa}
                for i, r in zip(o, g.iloc[o].itertuples())]

    def history(self, company_id) -> list[dict]:
        h = self.p[self.p.company_id == company_id].sort_values("fiscal_year")
        return [{"fiscal_year": int(r["fiscal_year"]), **{k: r[k] for k in SIGN},
                 "leverage_score": r["V_S2"], "profitability_score": r["V_S3"], "asset_return_score": r["V_S4"],
                 "accounting_basis": "IAS 29 restated" if r["fiscal_year"] >= C.IAS29_START and r["peer_class"] == "corporate"
                 else "nominal"} for r in h.to_dict("records")]

    def trends(self, company_id, year) -> dict:
        """Direction of each vulnerability score inside one accounting regime (IAS 29 from FY2023)."""
        h = [x for x in self.history(company_id) if x["fiscal_year"] <= year]
        if not h:
            return {"years": [], "dimensions": {}}
        same = [x for x in h if x["accounting_basis"] == h[-1]["accounting_basis"]]
        out = {}
        for k in ("leverage", "profitability", "asset_return"):
            s = [(x["fiscal_year"], x[f"{k}_score"]) for x in same if np.isfinite(x[f"{k}_score"])]
            if len(s) < 2:
                out[k] = {"direction": "not enough comparable years", "years": len(s)}
                continue
            step, total = np.diff([v for _, v in s]), s[-1][1] - s[0][1]
            d = ("stable" if abs(total) < C.TREND_TRIGGER and np.abs(step).max() < C.TREND_TRIGGER else
                 "volatile" if abs(total) < C.TREND_TRIGGER else "worsening" if total > 0 else "improving")
            out[k] = {"direction": d, "change_points": total, "from_year": s[0][0], "to_year": s[-1][0], "years": len(s)}
        return {"years": [x["fiscal_year"] for x in h], "comparable_from": same[0]["fiscal_year"], "dimensions": out,
                "note": "Change of the 0-100 vulnerability score; positive is worse. Years before and after IAS 29 are not mixed."}
