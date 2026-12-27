"""Final recommendation service: the engine plus the context, sub-strategy and simulation layers.

This is the class a web backend should use. All results are plain JSON-serialisable dicts."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from . import config as C
from . import liquidity, optimization, simulation, substrategies
from .peers import PeerBenchmark
from .recommendation_engine import AMOUNTS, DETAIL, DIRECT, OPTIONAL, FinRecEngine
from .strategy_catalog import CATALOG

DEFINITIONS = {
    "vulnerability_score": "0-100. Share of 2020-2023 reference peers with a better ratio. Relative position, not a probability.",
    "suitability_rating": "1-5. How strongly a strategy addresses the weak ratio (0.5 + vulnerability / 20). Not proof that it works.",
    "priority_score": "0-110. Vulnerability plus at most 10 documented points for trend, losses and asset turnover, then caps. Sets the order of action.",
    "bankruptcy_probability": "Not estimated. No verified default or bankruptcy labels exist in the data, so no score here may be read as one.",
}
BANKRUPTCY = {"value": None, "status": "not_estimated", "reason": "The dataset has no verified bankruptcy or default labels."}


def clean(x):
    """NaN and numpy types to JSON types; floats to six significant decimals."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return round(float(x), 6) if math.isfinite(x) else None
    return x


def _fold(s):
    """Case-insensitive search that treats Turkish and plain letters alike."""
    return str(s).translate(str.maketrans("ıİşŞğĞüÜöÖçÇ", "iissgguuoocc")).lower()


class FinRecAdvisor:
    def __init__(self, engine: FinRecEngine | None = None):
        self.engine = engine or FinRecEngine.load()
        self.peers = PeerBenchmark(self.engine.profiles, self.engine.scorer.transform(self.engine.profiles),
                                   {u: self.engine._filed_items(u) for u in self.engine.profiles.user_id})
        f = C.EXTERNAL / "company_links.csv"
        self._links = pd.read_csv(f) if f.exists() else pd.DataFrame(columns=["kap_member_id", "company_id", "years_do_not_overlap"])
        self._links = self._links[self._links.years_do_not_overlap.astype(bool)]
        p = self.engine.profiles.sort_values("fiscal_year")
        g = p.groupby("company_id")
        self._companies = g[["company_name", "ticker", "sector_group", "peer_class"]].last().assign(years=g.fiscal_year.apply(list)).reset_index()
        lines = {}
        for u in self.engine.profiles.user_id[self.engine.profiles.user_id.isin(set(self.engine.line_items) | set(self.engine.filings.index))]:
            lines.setdefault(u.rsplit("_", 1)[0], []).append(int(u.rsplit("_", 1)[1]))
        self._companies["statement_line_years"] = [sorted(lines.get(c, [])) for c in self._companies.company_id]
        self._key = [_fold(f"{n} {t if isinstance(t, str) else ''} {c}") for n, t, c in
                     zip(self._companies.company_name, self._companies.ticker, self._companies.company_id)]

    # ------------------------------------------------------------ lookups
    def metadata(self) -> dict:
        return clean({"engine_version": C.ENGINE_VERSION, "scoring_version": C.SCORING_VERSION, "definitions": DEFINITIONS,
                      "strategies": {k: {a: v[a] for a in ("name", "primary_indicator", "high_suitability_when", "limitations")} for k, v in CATALOG.items()},
                      "sub_strategies": {k: {"sub_strategy_id": k, **v} for k, v in substrategies.SUBCATALOG.items()},
                      "sector_groups": self.peers.sectors, "entity_types": C.PEER_CLASSES, "fiscal_years": self.peers.years,
                      "input_fields": {"amounts": AMOUNTS, "ratios_instead_of_amounts": DIRECT, "optional_statement_lines": OPTIONAL + DETAIL},
                      "levers": simulation.LEVERS, "lever_options": simulation.OPTIONS, "simulation_assumptions": simulation.DEFAULTS,
                      "scenario_presets": {k: v["label"] for k, v in simulation.PRESETS.items()}})

    def search_companies(self, text="", sector=None, year=None, limit=20) -> list[dict]:
        words, out = _fold(text).split(), []
        for key, r in zip(self._key, self._companies.to_dict("records")):
            if all(w in key for w in words) and (sector is None or r["sector_group"] == sector) and (year is None or year in r["years"]):
                out.append(r)
                if len(out) >= limit:
                    break
        return clean(out)

    def coverage(self) -> dict:
        """How much of the dataset has statement lines, per year, for non-financial companies."""
        p = self.engine.profiles
        p = p[p.peer_class == "corporate"]
        out = []
        for y, q in p.groupby("fiscal_year"):
            it = [self.engine._filed_items(u) for u in q.user_id]
            out.append({"fiscal_year": int(y), "companies": len(q), "with_statement_lines": sum(bool(x) for x in it),
                        "by_item": {k: sum(k in x for x in it) for k in DETAIL}})
        src = p[p.fiscal_year == C.TEST_YEAR].sector_source.value_counts()
        return clean({"non_financial_companies": out, "sector_source_latest_year": {k: int(v) for k, v in src.items()},
                      "note": "Items that are not counted are unknown, not zero."})

    def other_names(self, company_id) -> list[dict]:
        """Records of the same KAP member under another legal name. Shown as context; the ranking never uses them."""
        k = self._links[self._links.company_id == company_id].kap_member_id
        q = self._links[self._links.kap_member_id.isin(k) & (self._links.company_id != company_id)]
        return clean(q[["company_id", "company_name", "first_year", "last_year", "evidence_url"]].replace({np.nan: None}).to_dict("records")) if len(q) else []

    # ------------------------------------------------------------ analyses
    def analyze_company(self, company_id: str, fiscal_year: int | None = None) -> dict:
        years = sorted(y for c, y in self.engine._by_key if c == company_id)
        if not years:
            raise KeyError(f"Unknown company_id {company_id!r}")
        year = years[-1] if fiscal_year is None else int(fiscal_year)
        res = self.engine.recommend_existing_company(company_id, year)
        if res["mode"] == "history_only_outlook":
            return clean({"engine_version": C.ENGINE_VERSION, **res, "bankruptcy_probability": BANKRUPTCY})
        return self._enrich(res, self.engine.existing_inputs(company_id, year), company_id)

    def analyze_new_company(self, financial_data: dict) -> dict:
        self._check_sector(financial_data)
        return self._enrich(self.engine.recommend_new_company(financial_data), self.engine.new_inputs(financial_data), None)

    def _check_sector(self, data):
        s = data.get("sector_group") if isinstance(data, dict) else None
        if s is not None and s not in self.peers.sectors:
            raise ValueError(f"sector_group must be one of {self.peers.sectors}")

    def _enrich(self, res, x, company_id) -> dict:
        row = x["row"]
        cmp = self.peers.compare(row, company_id)
        v = self.engine.scorer.vulnerability(row)
        res = {"engine_version": C.ENGINE_VERSION, **res, "bankruptcy_probability": BANKRUPTCY,
               "other_names": self.other_names(company_id) if company_id else [],
               "statement_lines": self._statement_lines(row, company_id is not None), "financing": self._financing(row),
               "liquidity": liquidity.assess(row, cmp), "peer_comparison": cmp,
               "closest_sector_peers": self.peers.closest(row, v, company_id),
               "trends": self.peers.trends(company_id, row["fiscal_year"]) if company_id else
               {"years": [], "dimensions": {}, "note": "Enter previous_year to include a one-year trend in the priority."},
               "sub_strategies": substrategies.evaluate(row, x["prev"], self.peers, res, company_id),
               "data_reliability": self._reliability(row, res, cmp, company_id is not None), "definitions": DEFINITIONS}
        return clean(res)

    @staticmethod
    def _statement_lines(row, existing) -> dict:
        it = row.get("items") or {}
        src = row.get("items_source") if existing else ("user_input" if it else None)
        return {"source": src, "source_url": row.get("items_url") if existing else None, "items": it,
                "missing": [k for k in DETAIL if k not in it], "filing_flags": row.get("items_flags") or [],
                "note": "Missing items are unknown, not zero." + {
                    "kap_filing_collected": " The filing's total assets and equity equal the dataset.",
                    "kap_next_filing_comparatives": " Taken from the prior-year column of the next filing and scaled back to this year's purchasing power; "
                                                    "accepted because all totals show one common factor."}.get(src, "")}

    @staticmethod
    def _financing(row) -> dict:
        """Interest is reported separately from finance expense and never inferred from it."""
        it = row.get("items") or {}
        fe, ie, op = (it.get(k, math.nan) for k in ("finance_expense", "interest_expense", "operating_profit"))
        debt = it.get("short_term_borrowings", math.nan) + it.get("long_term_borrowings", math.nan)
        div = lambda a, b: a / b if b > 0 else math.nan
        return {"borrowings": debt, "finance_expense": fe, "interest_expense": ie,
                "interest_share_of_finance_expense": div(ie, fe) if ie <= fe else math.nan,
                "operating_profit_to_finance_expense": div(op, fe), "operating_profit_to_interest_expense": div(op, ie),
                "interest_to_year_end_borrowings": div(ie, debt) if debt >= C.MIN_BORROWINGS_TO_ASSETS * row.get("total_assets", math.nan) and ie <= 2 * debt else math.nan,
                "note": "Finance expense also contains exchange losses, bank charges and discounts, so it is not interest. Interest expense is the amount "
                        "in the cash flow statement adjustments (or entered by the user) and stays empty when not reported. Interest to year-end "
                        "borrowings is a rough rate, because borrowings change during the year; it is left empty when borrowings are negligible."}

    @staticmethod
    def _reliability(row, res, cmp, existing) -> dict:
        why, points = [], 0
        for s in res["recommendations"]:
            if s["suitability_basis"] != "rule_v2":
                points += 1
                why.append(f"{C.INDICATOR[s['strategy_id']][0].replace('_', ' ')} is " + ("estimated from similar companies" if s["suitability_basis"] == "model_estimate" else "not available"))
        if row["negative_equity"] or row.get("thin_equity"):
            points += 1
            why.append("equity is negative or very small, so Debt-to-Equity is unstable")
        if row.get("flag_leverage_recovered"):
            points += 1
            why.append("Debt-to-Equity was recovered from other statement items")
        if any("Balance check failed" in w or "exceeds 100%" in w or "exceed current assets" in w for w in res["data_quality_warnings"]):
            points += 1
            why.append("the entered figures fail a consistency check")
        minor = []
        if row.get("revenue_source") == "kap_filing":
            minor.append("revenue was corrected from the original KAP filing")
        if cmp["sector_source"] == "inferred_from_company_name":
            minor.append("sector is inferred from the company name")
        if cmp["sector_group"] is None:
            minor.append("sector is unknown, so all non-financial companies are used for comparison")
        if not existing:
            minor.append("figures were entered by the user and were not checked against a filing")
        return {"level": "High" if points == 0 and existing else "Medium" if points == 0 else "Medium" if points == 1 else "Low", "issues": why, "notes": minor}

    # ------------------------------------------------------------ what-if
    def _inputs(self, company_id, fiscal_year, financial_data):
        if (company_id is None) == (financial_data is None):
            raise ValueError("Give either company_id or financial_data")
        if financial_data is not None:
            self._check_sector(financial_data)
            return self.engine.new_inputs(financial_data)
        years = [y for c, y in self.engine._by_key if c == company_id]
        year = max(years, default=None) if fiscal_year is None else int(fiscal_year)
        if year not in years:
            raise KeyError(f"No statement for {company_id} in {fiscal_year}")
        return self.engine.existing_inputs(company_id, year)

    def _score(self, x, row, company_id):
        loss = row["net_income"] < 0
        streak = 0 if not loss else max(x["streak"], 1)
        mix = self.engine._liability_mix(row)
        r = self.engine._recommend(row, x["prev"], streak, [], "scenario", company_id, "", **mix)
        out = simulation.summary(r, row)
        liq = liquidity.assess(row, {"indicators": []})
        out["liquidity"] = {"level": liq["level"], "current_ratio": liq["ratios"].get("current_ratio")}
        return out

    def simulate(self, levers: dict | None = None, preset: str | None = None, company_id=None,
                 fiscal_year=None, financial_data=None) -> dict:
        x = self._inputs(company_id, fiscal_year, financial_data)
        row = x["row"]
        if row["peer_class"] != "corporate":
            raise ValueError("Simulation is available for non-financial companies only")
        if preset is not None:
            if preset not in simulation.PRESETS:
                raise ValueError(f"preset must be one of {sorted(simulation.PRESETS)}")
            levers = {**simulation.preset_levers(preset, row), **(levers or {})}
        if not levers:
            raise ValueError("Give at least one lever or a preset")
        new, notes, cash = simulation.run_levers(row, levers)
        before, after = self._score(x, row, company_id), self._score(x, new, company_id)
        delta = {k: after["ratios"][k] - before["ratios"][k] for k in after["ratios"]}
        moves = [f"{k.replace('_', ' ')}: {before['vulnerability'][k]['level']} to {after['vulnerability'][k]['level']}"
                 for k in after["vulnerability"] if before["vulnerability"][k]["level"] != after["vulnerability"][k]["level"]]
        return clean({"hypothetical": True, "company_id": company_id, "company_name": row["company_name"], "fiscal_year": row["fiscal_year"],
                      "preset": preset, "levers": levers, "before": before, "after": after, "ratio_change": delta,
                      "level_changes": moves or ["no vulnerability level changes"], "assumptions": notes,
                      "standing_assumptions": simulation.assumptions(levers), "cash_effects": cash,
                      "disclaimer": "Static what-if calculation. It shows arithmetic consequences, not an expected or verified outcome."})

    def compare_scenarios(self, company_id=None, fiscal_year=None, financial_data=None) -> dict:
        rows = []
        for name, p in simulation.PRESETS.items():
            try:
                r = self.simulate(preset=name, company_id=company_id, fiscal_year=fiscal_year, financial_data=financial_data)
                rows.append({"scenario": name, "label": p["label"], "composite": r["after"]["vulnerability"]["composite"],
                             "debt_to_equity": r["after"]["ratios"]["debt_to_equity"], "net_profit_margin": r["after"]["ratios"]["net_profit_margin"],
                             "roa": r["after"]["ratios"]["roa"], "priorities": r["after"]["priorities"], "level_changes": r["level_changes"]})
                base = r["before"]
            except ValueError as e:
                rows.append({"scenario": name, "label": p["label"], "error": str(e)})
        if all("error" in r for r in rows):
            raise ValueError(rows[0]["error"])
        return clean({"hypothetical": True, "before": base, "scenarios": rows, "standing_assumptions": simulation.assumptions({})})

    def optimize(self, company_id=None, fiscal_year=None, financial_data=None, **constraints) -> dict:
        x = self._inputs(company_id, fiscal_year, financial_data)
        row = x["row"]
        b = self.peers.benchmark("net_profit_margin", row.get("sector_group"), row["fiscal_year"], row["peer_class"], company_id)
        r = optimization.optimise(row, self.engine.scorer, peer_q3_margin=float(np.quantile(b["values"], .75)) if b else np.nan, **constraints)
        return clean({"hypothetical": True, "company_id": company_id, "company_name": x["row"]["company_name"],
                      "fiscal_year": x["row"]["fiscal_year"], "constraints": constraints, **r})

    def history(self, company_id, include_other_names=False) -> list[dict]:
        h = self.peers.history(company_id)
        if include_other_names and h:
            h = [{**x, "company_id": company_id} for x in h]
            for o in self.other_names(company_id):
                h += [{**x, "company_id": o["company_id"]} for x in self.peers.history(o["company_id"])]
            h.sort(key=lambda x: x["fiscal_year"])
        if not h:
            raise KeyError(f"Unknown company_id {company_id!r}")
        return clean(h)
