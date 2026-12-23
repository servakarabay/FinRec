"""Inference API for existing and new companies. Outputs are JSON-serialisable dicts.

Four scores are kept apart:
  vulnerability score      V, 0-100 adverse percentile against the frozen training reference
  strategy suitability     1-5, monotone transform of V (0.5 + V/20)
  model-predicted score    1-5, feature-kNN estimate of the original v1 rating (cross-check)
  priority score / level   V plus at most +/-10 points of documented adjustments, after caps
                           (so the priority score can range from 0 to 110)
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd

from . import config as C
from . import explain
from .data_preprocessing import load_line_items, load_verified_filings
from .financial_scoring import ReferenceScorer, suitability
from .models import FeatureKNN, LaggedRidge, S
from .risk_assessment import band, composite
from .strategy_catalog import CATALOG, select_actions

NAN = float("nan")
PEER_LABEL = {"corporate": "non-financial", "bank": "bank / asset-management",
              "finance": "leasing, factoring and financing", "insurance": "insurance",
              "spv": "non-financial"}
DISCLAIMER = ("Relative vulnerability indicators and analytical suggestions only. Not a credit "
              "rating, default probability or investment advice; financial benefit is not validated.")
AMOUNTS = ("short_term_liabilities", "long_term_liabilities", "equity", "revenue",
           "net_profit", "total_assets")
OPTIONAL = ("interest_bearing_debt",)
# Optional statement lines: used by the liquidity and sub-strategy layers, never by the ranking.
DETAIL = ("current_assets", "cash", "trade_receivables", "inventories", "trade_payables",
          "short_term_borrowings", "long_term_borrowings", "cost_of_sales", "gross_profit",
          "operating_profit", "finance_expense", "interest_expense", "operating_cash_flow")
DIRECT = ("debt_to_equity", "net_profit_margin", "roa")


def _r(x, n=4):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


class FinRecEngine:
    def __init__(self, scorer, knn, ridge, profiles, train, settings):
        self.scorer, self.knn, self.ridge = scorer, knn, ridge
        self.profiles, self.train, self.settings = profiles, train, settings
        self._by_key = {(c, int(y)): i for i, (c, y) in
                        enumerate(zip(profiles.company_id, profiles.fiscal_year))}

    @classmethod
    def load(cls, artifacts=C.ARTIFACTS) -> "FinRecEngine":
        settings = json.loads((artifacts / "engine_settings.json").read_text())
        scorer = ReferenceScorer.load(artifacts / "reference_scorer.json")
        train = pd.read_csv(artifacts / "knn_training_profiles.csv")
        knn = FeatureKNN(settings["knn"]["k"], settings["knn"]["weighting"]).fit(
            train[["V_S2", "V_S3", "V_S4"]], train[["Y_S2", "Y_S3", "Y_S4"]],
            train.peer_class, train.company_id)
        ridge = LaggedRidge(settings["ridge"]["alpha"])
        ridge.coef = np.array(settings["ridge"]["coef"])
        profiles = pd.read_csv(C.PROCESSED / "company_year_profiles.csv")
        return cls(scorer, knn, ridge, profiles, train, settings)

    # ------------------------------------------------------------ shared inputs
    @property
    def filings(self):
        if not hasattr(self, "_filings"):
            self._filings = load_verified_filings()
        return self._filings

    def existing_inputs(self, company_id, fiscal_year) -> dict:
        """Statement row, previous row and loss streak of a dataset company (thousand TL)."""
        i = self._by_key[(company_id, int(fiscal_year))]
        row = self.profiles.iloc[i].to_dict()
        row["items"] = self._filed_items(row["user_id"])
        row.update(self._filed_source(row["user_id"]))
        prev = self._by_key.get((company_id, int(fiscal_year) - 1))
        if prev is not None:
            prev = self.profiles.iloc[prev].to_dict()
            prev["items"] = self._filed_items(prev["user_id"])
        streak, y = 0, int(fiscal_year)
        while (company_id, y) in self._by_key:
            if not self.profiles.roa.iat[self._by_key[(company_id, y)]] < 0:
                break
            streak, y = streak + 1, y - 1
        return {"row": row, "prev": prev, "streak": streak, **self._liability_mix(row)}

    def _filed_items(self, user_id) -> dict:
        """Statement lines in thousand TL. The collected KAP table comes first; the hand-verified filings fill in."""
        if user_id in self.line_items:
            return dict(self.line_items[user_id]["items"])
        if user_id not in self.filings.index:
            return {}
        f = self.filings.loc[user_id]
        return {k: float(f[k]) / 1000 for k in DETAIL if k in f.index and np.isfinite(f[k])}

    @property
    def line_items(self) -> dict:
        if not hasattr(self, "_line_items"):
            self._line_items = load_line_items(DETAIL)
        return self._line_items

    def _filed_source(self, user_id) -> dict:
        """Provenance of the statement lines, and the prior-year column of the same filing."""
        x = self.line_items.get(user_id)
        if x:
            return {"items_source": "kap_filing_collected" if x["basis"] == "own_filing" else "kap_next_filing_comparatives", "items_url": x["url"], "items_flags": x["flags"],
                    "mixed_finance_sector": x["mixed_finance_sector"], "prior_items": x["prior"]}
        if user_id in self.filings.index:
            return {"items_source": "kap_filing_hand_verified", "items_url": self.filings.source_url[user_id], "items_flags": [],
                    "mixed_finance_sector": False, "prior_items": {}}
        return {"items_source": None, "items_url": None, "items_flags": [], "mixed_finance_sector": False, "prior_items": {}}

    @staticmethod
    def _liability_mix(row) -> dict:
        st, lt = row.get("short_term_liabilities", NAN), row.get("long_term_liabilities", NAN)
        it, tl = row.get("items") or {}, row["total_liabilities"]
        fd = it.get("short_term_borrowings", NAN) + it.get("long_term_borrowings", NAN)
        return {"st_share": st / (st + lt) if np.isfinite(st + lt) and st + lt > 0 else None,
                "fin_share": fd / tl if np.isfinite(fd) and tl > 0 and fd <= tl else None}

    # ------------------------------------------------------------ public API
    def find_company(self, text: str) -> pd.DataFrame:
        m = self.profiles[self.profiles.company_name.str.contains(text, case=False, regex=False)]
        return m.groupby(["company_id", "company_name"]).fiscal_year.agg(["min", "max"]).reset_index()

    def recommend_existing_company(self, company_id: str, fiscal_year: int) -> dict:
        i = self._by_key.get((company_id, int(fiscal_year)))
        if i is None:
            return self._historical_only(company_id, int(fiscal_year))
        x = self.existing_inputs(company_id, fiscal_year)
        row = x["row"]
        warnings = []
        if row["revenue_source"] == "kap_filing":
            warnings.append("The source revenue cell held a footnote number; revenue was replaced by the amount in the original KAP filing.")
            if "finance_sector" in self.filings.status[row["user_id"]]:
                warnings.append("Revenue is gross turnover of securities trading, so the net margin is structurally thin.")
        elif row["flag_note_number_revenue"]:
            warnings.append("Source revenue cell holds a footnote number, not an amount; net profit margin was discarded.")
        if row["net_income_source"] == "kap_filing":
            warnings.append("Net income was also replaced by the amount in the original KAP filing.")
        elif row["flag_note_number_net_income"]:
            warnings.append("Source net income cell also holds a footnote number; ROA was discarded.")
        if row["flag_leverage_recovered"]:
            warnings.append("D/E was recovered from net income, ROA and equity because source liabilities were footnote numbers.")
        if row["flag_immaterial_revenue"]:
            warnings.append("Revenue is zero, negative or below 0.1% of assets; net profit margin is not interpretable.")
        return self._recommend(row, x["prev"], x["streak"], warnings, mode="existing_company",
                               exclude=company_id, units="thousand TL",
                               st_share=x["st_share"], fin_share=x["fin_share"])

    def new_inputs(self, financial_data: dict) -> dict:
        row, prev, extra, warnings = self._parse_new(financial_data)
        streak = 0
        if row["roa"] < 0 or row["net_income"] < 0:
            streak = 2 if prev and (prev["roa"] < 0 or prev["net_income"] < 0) else 1
        return {"row": row, "prev": prev, "streak": streak, "warnings": warnings, **extra}

    def recommend_new_company(self, financial_data: dict) -> dict:
        x = self.new_inputs(financial_data)
        row, prev, streak, warnings = x["row"], x["prev"], x["streak"], x["warnings"]
        extra = {"st_share": x["st_share"], "fin_share": x["fin_share"]}
        return self._recommend(row, prev, streak, warnings, mode="new_company",
                               exclude=None, units="input currency units", **extra)

    # ------------------------------------------------------------ input parsing
    def _parse_new(self, data: dict):
        if not isinstance(data, dict):
            raise TypeError("financial_data must be a dict")
        known = set(AMOUNTS) | set(OPTIONAL) | set(DIRECT) | set(DETAIL) | {
            "company_name", "entity_type", "sector_group", "fiscal_year", "previous_year"}
        unknown = set(data) - known
        if unknown:
            raise ValueError(f"Unknown fields: {sorted(unknown)}. Accepted: {sorted(known)}")
        peer = data.get("entity_type", "corporate")
        if peer not in C.PEER_CLASSES:
            raise ValueError(f"entity_type must be one of {C.PEER_CLASSES}")
        year = int(data.get("fiscal_year", C.TEST_YEAR))
        warnings = []
        row = self._ratios(data, warnings)
        row.update(company_id=None, company_name=data.get("company_name", "New company"),
                   fiscal_year=year, peer_class=peer, sector_group=data.get("sector_group"),
                   items=self._items(data, warnings))
        prev = None
        if data.get("previous_year"):
            bad = set(data["previous_year"]) - set(AMOUNTS) - set(OPTIONAL) - set(DIRECT) - set(DETAIL)
            if bad:
                raise ValueError(f"Unknown previous_year fields: {sorted(bad)}")
            prev = self._ratios(data["previous_year"], [])
            prev.update(fiscal_year=year - 1, peer_class=peer, items=self._items(data["previous_year"], []))
        st, lt = self._num(data, "short_term_liabilities"), self._num(data, "long_term_liabilities")
        row.update(short_term_liabilities=st, long_term_liabilities=lt)
        fd = self._num(data, "interest_bearing_debt")
        if not np.isfinite(fd):
            fd = row["items"].get("short_term_borrowings", NAN) + row["items"].get("long_term_borrowings", NAN)
        tl = row["total_liabilities"]
        extra = {"st_share": st / (st + lt) if np.isfinite(st + lt) and st + lt > 0 else None,
                 "fin_share": fd / tl if np.isfinite(fd) and tl > 0 else None}
        if np.isfinite(fd) and row["equity"] > 0:
            row["financial_debt_to_equity"] = fd / row["equity"]
        if extra["fin_share"] is not None and extra["fin_share"] > 1:
            warnings.append("Interest-bearing debt exceeds total liabilities; it was ignored.")
            extra["fin_share"] = None
            row.pop("financial_debt_to_equity", None)
        return row, prev, extra, warnings

    @staticmethod
    def _num(data, key):
        v = data.get(key)
        if v is None:
            return NAN
        if isinstance(v, bool) or not isinstance(v, (int, float, np.number)):
            raise ValueError(f"{key} must be a number, got {v!r}")
        return float(v) if math.isfinite(v) else NAN

    def _items(self, d, warnings) -> dict:
        """Optional statement lines, with the sign and containment checks that must always hold."""
        it = {k: self._num(d, k) for k in DETAIL}
        for k in DETAIL:
            if k not in ("gross_profit", "operating_profit", "operating_cash_flow") and it[k] < 0:
                raise ValueError(f"{k} cannot be negative (enter expenses as positive amounts)")
        if not np.isfinite(it["cost_of_sales"]):
            it["cost_of_sales"] = self._num(d, "revenue") - it["gross_profit"]
        if not np.isfinite(it["gross_profit"]):
            it["gross_profit"] = self._num(d, "revenue") - it["cost_of_sales"]
        parts = sum(v for v in (it["cash"], it["trade_receivables"], it["inventories"]) if np.isfinite(v))
        if parts > it["current_assets"] * (1 + C.BALANCE_TOLERANCE):
            warnings.append("Cash, receivables and inventories exceed current assets; check the entered amounts.")
        if it["interest_expense"] > it["finance_expense"] * (1 + C.BALANCE_TOLERANCE):
            warnings.append("Interest expense exceeds finance expense; check whether part of the interest is shown elsewhere.")
        if it["current_assets"] > self._num(d, "total_assets") * (1 + C.BALANCE_TOLERANCE):
            raise ValueError("current_assets cannot exceed total_assets")
        return {k: v for k, v in it.items() if np.isfinite(v)}

    def _ratios(self, d, warnings) -> dict:
        g = lambda k: self._num(d, k)
        st, lt, eq, rev, ni, ta = (g(k) for k in AMOUNTS)
        for k in ("short_term_liabilities", "long_term_liabilities", "interest_bearing_debt"):
            if g(k) < 0:
                raise ValueError(f"{k} cannot be negative")
        tl = st + lt
        if not np.isfinite(tl) and np.isfinite(ta) and np.isfinite(eq):
            tl = ta - eq
            warnings.append("Liabilities are incomplete; total liabilities were set to total assets minus equity.")
        if not np.isfinite(ta) and np.isfinite(tl) and np.isfinite(eq):
            ta = tl + eq
            warnings.append("Total assets are missing; liabilities plus equity were used.")
        if np.isfinite(ta) and np.isfinite(tl + eq) and ta > 0 and abs(ta - tl - eq) > C.BALANCE_TOLERANCE * ta:
            warnings.append(f"Balance check failed: total assets differ from liabilities plus equity by {abs(ta - tl - eq) / ta:.1%}.")
        if np.isfinite(ta) and ta <= 0:
            warnings.append("Total assets are zero or negative; ROA is undefined.")
            ta = NAN
        de = tl / eq if eq > 0 else NAN
        roa = ni / ta
        npm, immaterial = NAN, False
        if np.isfinite(rev):
            immaterial = rev <= 0 or (np.isfinite(ta) and rev < C.MIN_REVENUE_TO_ASSETS * ta)
            if immaterial:
                warnings.append("Revenue is zero, negative or below 0.1% of assets; net profit margin is not interpretable.")
            else:
                npm = ni / rev
        neg = bool(eq <= 0)
        for k in DIRECT:                       # direct ratios only fill what amounts cannot give
            v = g(k)
            if not np.isfinite(v):
                continue
            if k == "debt_to_equity" and not np.isfinite(de) and not neg:
                if v < 0:
                    neg = True
                    warnings.append("A negative D/E was entered; it is interpreted as negative equity.")
                else:
                    de = v
            elif k == "net_profit_margin" and not np.isfinite(npm) and not immaterial:
                npm = v
                if abs(v) > 1:
                    warnings.append("Net profit margin exceeds 100%; enter ratios as decimals (0.05 = 5%).")
            elif k == "roa" and not np.isfinite(roa):
                roa = v
                if abs(v) > 1:
                    warnings.append("ROA exceeds 100%; enter ratios as decimals (0.05 = 5%).")
        turn = rev / ta if rev > 0 and ta > 0 else NAN
        if not np.isfinite(turn) and np.isfinite(npm) and npm != 0 and np.isfinite(roa) and roa / npm > 0:
            turn = roa / npm
        return {"equity": eq, "revenue": rev, "net_income": ni, "total_assets": ta,
                "total_liabilities": tl, "debt_to_equity": de, "net_profit_margin": npm,
                "roa": roa, "asset_turnover": turn, "negative_equity": neg,
                "thin_equity": bool(eq > 0 and ta > 0 and eq / ta < C.THIN_EQUITY_TO_ASSETS)}

    # ------------------------------------------------------------ core logic
    def _recommend(self, row, prev, streak, warnings, mode, exclude, units,
                   st_share=None, fin_share=None) -> dict:
        year, peer = int(row["fiscal_year"]), row["peer_class"]
        v = self.scorer.vulnerability(row)
        bands = {s: band(v[s]) for s in S}
        comp_score, comp_band = composite(v, row["negative_equity"])
        x = np.array([v[s] for s in S])
        model = self.knn.predict_one(x, peer, exclude)
        need, estimated = dict(v), {}
        for j, s in enumerate(S):
            if not np.isfinite(v[s]) and s in self.settings["imputable_strategies"] \
                    and np.isfinite(model[j]) and peer == "corporate":
                need[s], estimated[s] = float(np.clip((model[j] - 0.5) * 20, 0, 100)), True

        loss = None
        for k in ("roa", "net_profit_margin", "net_income"):
            if np.isfinite(row.get(k, NAN)):
                loss = bool(row[k] < 0)
                break
        if estimated.get("S3") and loss:        # margin size unknown, but its sign is known
            need["S3"] = max(need["S3"], C.LOSS_FLOOR)
        t_med = self.scorer.value_at("asset_turnover", 50, year, peer)
        driver = "unknown"
        if np.isfinite(v["turnover"]) and need["S4"] >= C.MODERATE_CUT:
            driver = ("turnover" if v["turnover"] >= C.DRIVER_HIGH else
                      "margin" if v["turnover"] <= C.DRIVER_LOW else "mixed")
        comparable = prev is not None and (peer != "corporate" or
                                           not (year - 1 < C.IAS29_START <= year))
        ctx = {"negative_equity": bool(row["negative_equity"]), "loss": loss,
               "loss_streak": streak, "bands": bands, "driver": driver, "estimated": estimated,
               "turnover": row.get("asset_turnover", NAN), "turnover_median": t_med,
               "previous": prev, "trend_comparable": comparable, "peer_label": PEER_LABEL[peer],
               "financial_institution": peer in ("bank", "finance", "insurance"),
               "st_share": st_share, "fin_share": fin_share,
               "fin_focus": "borrowings" if (fin_share or 0) >= 0.5 else "payables and other operating liabilities"}
        pv = self.scorer.vulnerability(prev) if comparable else None

        recs = []
        for j, s in enumerate(S):
            score, adj, level, note = self._priority(s, need, bands, ctx, pv, peer, estimated)
            rec = {
                "strategy_id": s, "strategy_name": CATALOG[s]["name"], "rank": None,
                "priority_level": level, "priority_score": _r(score, 1),
                "urgency": self._urgency(s, level, ctx),
                "vulnerability_score": _r(v[s], 1), "vulnerability_level": bands[s],
                "suitability_rating": _r(suitability(need[s]), 2) if np.isfinite(need[s]) else None,
                "suitability_basis": ("model_estimate" if estimated.get(s) else
                                      "rule_v2" if np.isfinite(v[s]) else "not_available"),
                "model_predicted_suitability": _r(model[j], 2),
                "priority_adjustments": adj,
                "reasoning": explain.reasoning(s, row, v[s], bands[s], ctx, self.scorer),
                "gap_to_next_band": explain.gap(s, row, self.scorer, bands[s])
                if peer != "spv" and not (s == "S2" and ctx["financial_institution"]) else None,
                "actions": select_actions(s, level, ctx) if level in ("High", "Medium", "Low") else []}
            if note:
                rec["reasoning"].append(note)
            recs.append(rec)
        order = sorted(recs, key=lambda r: (r["priority_score"] is None,
                                            -(r["priority_score"] or 0),
                                            -(r["vulnerability_score"] or 0), r["strategy_id"]))
        rank = 0
        for r in order:
            if r["priority_score"] is not None:
                rank += 1
                r["rank"] = rank
        for a, b in zip(order, order[1:]):
            if a["rank"] and b["rank"] and a["priority_score"] - b["priority_score"] <= C.NEAR_TIE_POINTS:
                a["near_tie_with_next"] = True
        warnings = warnings + self._warnings(row, v, bands, comp_band, peer, year, model, estimated)
        fields = ["debt_to_equity", "net_profit_margin", "roa", "asset_turnover"]
        profile = {k: _r(row.get(k, NAN), 6) for k in fields}
        profile.update({k: _r(row.get(k, NAN), 3) for k in
                        ("equity", "total_liabilities", "total_assets", "revenue", "net_income")})
        profile["negative_equity"] = bool(row["negative_equity"])
        profile["monetary_units"] = units
        if "financial_debt_to_equity" in row:
            profile["interest_bearing_debt_to_equity"] = _r(row["financial_debt_to_equity"])
        return {
            "mode": mode, "scoring_version": C.SCORING_VERSION,
            "company_id": row.get("company_id"), "company_name": row["company_name"],
            "fiscal_year": year, "peer_class": peer,
            "headline": explain.headline(row["company_name"], order),
            "financial_profile": profile,
            "vulnerability": {
                **{C.DIMENSION[s]: {"score": _r(v[s], 1), "level": bands[s]} for s in S},
                "composite": {"score": _r(comp_score, 1), "level": comp_band}},
            "recommendations": order,
            "similar_companies": self.similar_companies(x, peer, exclude),
            "data_quality_warnings": warnings, "disclaimer": DISCLAIMER}

    @staticmethod
    def _priority(s, need, bands, ctx, pv, peer, estimated):
        base, adj = need[s], []
        if peer == "spv":
            return NAN, adj, "Not applicable", ("Sukuk issuance vehicle: high leverage and near-zero profit are "
                                                "structural pass-through features, so corporate strategies are not ranked.")
        if not np.isfinite(base):
            return NAN, adj, "Not assessed", None
        score = base
        if base >= C.MODERATE_CUT:              # evidence can only strengthen an existing need
            if s == "S4" and ctx["driver"] == "turnover":
                adj.append({"reason": "weak asset turnover confirms an asset-use problem", "points": C.DRIVER_POINTS})
            if s == "S2" and ctx["loss"]:
                adj.append({"reason": "net loss erodes equity", "points": C.COMPOUND_POINTS})
            if s == "S3" and bands["S2"] == "High":
                adj.append({"reason": "high leverage limits loss absorption", "points": C.COMPOUND_POINTS})
            if s == "S4" and ctx["driver"] == "margin":
                adj.append({"reason": "low return is margin-driven, see S3", "points": -C.DRIVER_POINTS})
            if pv is not None and np.isfinite(pv[s]) and not estimated.get(s):
                d = base - pv[s]
                if abs(d) >= C.TREND_TRIGGER:
                    adj.append({"reason": f"need score {'worsened' if d > 0 else 'improved'} by {abs(d):.0f} points in one year",
                                "points": math.copysign(C.TREND_POINTS, d)})
        score += sum(a["points"] for a in adj)
        note = None
        if s == "S2" and ctx["financial_institution"]:
            score, note = min(score, C.HIGH_CUT - 0.1), "Priority is capped at Medium: funding liabilities are part of the business model of financial institutions."
        if estimated.get(s):
            score = min(score, C.HIGH_CUT - 0.1)
        level = "High" if score >= C.HIGH_CUT else "Medium" if score >= C.MODERATE_CUT else "Low"
        # A strategy never becomes High through adjustments alone.
        if level == "High" and bands[s] != "High":
            score, level = C.HIGH_CUT - 0.1, "Medium"
        return score, adj, level, note

    @staticmethod
    def _urgency(s, level, ctx):
        if level in ("Not applicable", "Not assessed"):
            return level
        if level == "High":
            hi_lev = ctx["bands"]["S2"] == "High"
            now = {"S2": ctx["negative_equity"] or (hi_lev and ctx["loss"]),
                   "S3": ctx["loss_streak"] >= 2 or (hi_lev and ctx["loss"]),
                   "S4": ctx["driver"] == "turnover" and ctx["loss"]}[s]
            return "Immediate review" if now else "Near-term review"
        return "Planned review" if level == "Medium" else "Monitor"

    def _warnings(self, row, v, bands, comp_band, peer, year, model, estimated):
        w = []
        if row["negative_equity"]:
            w.append("Zero or negative equity: D/E is undefined and leverage vulnerability is set to High by rule.")
        if row.get("thin_equity"):
            w.append("Equity is below 1% of total assets; D/E is extreme because of a very small denominator.")
        for s in S:
            if bands[s] == "Insufficient information":
                w.append(f"Insufficient information for {C.DIMENSION[s].replace('_', ' ')} vulnerability"
                         + (" (suitability estimated from similar companies)." if estimated.get(s) else "."))
        if comp_band == "Insufficient information":
            w.append("Composite vulnerability needs leverage and at least one earnings indicator; no category is given.")
        if np.isfinite(row["net_profit_margin"]) and abs(row["net_profit_margin"]) > 1:
            w.append("Absolute net profit exceeds revenue: the margin is dominated by non-operating items.")
        for s in S:
            n = len(self.scorer.reference(C.INDICATOR[s][0], year, peer))
            if np.isfinite(v[s]) and n < C.MIN_REFERENCE_N:
                w.append(f"Small reference group for {C.INDICATOR[s][0]} (n={n}); the percentile is imprecise.")
        if peer == "corporate":
            w.append("Scores compare with all non-financial companies; read them together with the sector comparison.")
        for j, s in enumerate(S):
            if np.isfinite(v[s]) and np.isfinite(model[j]) and abs(model[j] - suitability(v[s])) > 1.25:
                w.append(f"Rule and model disagree for {s} ({suitability(v[s]):.1f} vs {model[j]:.1f}); review manually.")
        return w

    def similar_companies(self, x, peer, exclude=None, k=5) -> list[dict]:
        """Closest training (2020-2023) profiles, one per company. Distance is in percentile
        points: 0 = identical relative position. It is not a probability."""
        idx, d = self.knn.neighbours(x, peer, exclude, k=len(self.train))
        out, seen = [], set()
        for i, dist in zip(idx, d):
            t = self.train.iloc[i]
            if t.company_id in seen:
                continue
            seen.add(t.company_id)
            out.append({"company_id": t.company_id, "company_name": t.company_name,
                        "fiscal_year": int(t.fiscal_year), "distance": round(float(dist), 2),
                        "debt_to_equity": _r(t.debt_to_equity), "net_profit_margin": _r(t.net_profit_margin),
                        "roa": _r(t.roa), "original_ratings": {s: _r(t[f"Y_{s}"], 0) for s in S}})
            if len(out) == k:
                break
        return out

    # ------------------------------------------------------------ scenario B
    def _historical_only(self, company_id, year) -> dict:
        years = sorted(y for c, y in self._by_key if c == company_id)
        if not years:
            raise KeyError(f"Unknown company_id {company_id!r}; use recommend_new_company instead.")
        if year - 1 not in years or year <= max(years):
            raise KeyError(f"No {year} statement for {company_id}. Available years: {years}; "
                           f"a history-based outlook is possible for {max(years) + 1} only.")
        row = self.profiles.iloc[self._by_key[(company_id, year - 1)]].to_dict()
        if row["peer_class"] == "spv":
            raise ValueError("No outlook is produced for sukuk issuance vehicles.")
        v = self.scorer.vulnerability(row)
        pred = self.ridge.predict(np.array([[v[s] for s in S]]))[0]
        usable = [np.isfinite(v[s]) for s in S]
        order = sorted((j for j in range(3) if usable[j]), key=lambda j: -pred[j])
        return {"mode": "history_only_outlook", "scoring_version": C.SCORING_VERSION,
                "company_id": company_id, "company_name": row["company_name"], "fiscal_year": year,
                "based_on_fiscal_year": year - 1,
                "headline": f"{row['company_name']}: outlook for {year} from {year - 1} ratios; replace it when {year} statements are available.",
                "recommendations": [
                    {"strategy_id": S[j], "strategy_name": CATALOG[S[j]]["name"], "rank": i + 1,
                     "forecast_suitability": _r(pred[j], 2),
                     "priority_level": "Medium (provisional)" if pred[j] >= 3.5 else "Low (provisional)",
                     "last_known_vulnerability": band(v[S[j]])} for i, j in enumerate(order)],
                "data_quality_warnings": ["Forecast, not an assessment: current-year statements were not available.",
                                          "Priority is provisional and never High without current statements."],
                "disclaimer": DISCLAIMER}


_ENGINE: FinRecEngine | None = None


def _engine() -> FinRecEngine:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = FinRecEngine.load()
    return _ENGINE


def recommend_existing_company(company_id: str, fiscal_year: int) -> dict:
    return _engine().recommend_existing_company(company_id, fiscal_year)


def recommend_new_company(financial_data: dict) -> dict:
    return _engine().recommend_new_company(financial_data)
