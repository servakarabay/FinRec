"""FinRec web server:  python run.py

Serves the built interface and two groups of JSON routes:
  /api/engine/*   the engine's own HTTP API (engine/api.py), mounted unchanged
  /api/*          list and overview routes, which only select and count engine results"""
import gzip
import json
from collections import Counter
from functools import lru_cache

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import ROOT
from .build_index import INDEX

import api as engine_api  # noqa: E402  (engine/api.py; the path is set in webapp/__init__.py)

STATIC = ROOT / "webapp" / "static"
KAP_URL = "https://kap.org.tr/tr/Bildirim/{}"
LEVELS = ("Low", "Moderate", "High", "Insufficient information")
DIMENSIONS = ("composite", "leverage", "profitability", "asset_return")
TIMELINE_INDICATORS = ("debt_to_equity", "net_profit_margin", "roa", "asset_turnover", "equity_ratio", "short_term_share",
                       "current_ratio", "operating_margin", "borrowings_to_assets", "cash_conversion_cycle")

app = FastAPI(title="FinRec", version="1.0.0")
app.add_middleware(GZipMiddleware, minimum_size=2000)
app.mount("/api/engine", engine_api.app)


def _num(x):
    return None if x is None or not np.isfinite(x) else round(float(x), 6)


def _text(x):
    return x if isinstance(x, str) else None


@lru_cache
def index() -> pd.DataFrame:
    """Engine results per company-year, joined with the engine's own company directory."""
    with gzip.open(INDEX) as f:
        d = pd.DataFrame(json.load(f))
    p = engine_api.advisor().engine.profiles
    names = p[["company_id", "fiscal_year", "company_name", "ticker", "sector_group", "sector_source", "kap_notification_id"]]
    d = d.merge(names, on=["company_id", "fiscal_year"], validate="one_to_one")
    if len(d) != len(p):
        raise RuntimeError("The index does not match the engine data. Run: python -m webapp.build_index")
    return d


def _year(year: int | None) -> int:
    years = sorted(index().fiscal_year.unique())
    if year is None:
        return int(years[-1])
    if year not in years:
        raise HTTPException(404, f"No data for fiscal year {year}")
    return year


@app.get("/api/explorer")
def explorer(year: int | None = None):
    """Every company of one fiscal year. Filtering happens in the browser."""
    y = _year(year)
    d = index()[index().fiscal_year == y]
    fields = ["company_id", "company_name", "ticker", "sector_group", "sector_source", "entity_type", "debt_to_equity", "net_profit_margin",
              "roa", "negative_equity", "total_assets", "revenue", "composite_score", "composite_level", "leverage_level", "profitability_level",
              "asset_return_level", "leverage_score", "profitability_score", "asset_return_score", "liquidity_level", "top_strategy", "top_priority",
              "top_priority_score", "reliability"]
    rows = json.loads(d[fields].to_json(orient="records", force_ascii=False))
    return {"fiscal_year": y, "years": [int(v) for v in sorted(index().fiscal_year.unique())], "companies": rows}


@app.get("/api/overview")
def overview(year: int | None = None):
    y, d = _year(year), index()
    q = d[d.fiscal_year == y]
    corp = q[q.entity_type == "corporate"]
    a = engine_api.advisor()
    lines = d[(d.entity_type == "corporate") & (d.statement_items.str.len() > 0)]

    levels = lambda frame, k: {v: int((frame[f"{k}_level"] == v).sum()) for v in LEVELS}
    subs = {k: Counter() for k in a.metadata()["sub_strategies"]}
    for s in corp.sub_status:
        for k, status in s.items():
            subs[k][status] += 1
    sectors = []
    for name, g in q.groupby("sector_group"):
        sectors.append({"sector": name, "entity_types": sorted(g.entity_type.unique()), "companies": len(g), "levels": levels(g, "composite"),
                        "median": {k: _num(g[k].median()) for k in ("debt_to_equity", "net_profit_margin", "roa", "composite_score")},
                        "top_strategies": {k: int(v) for k, v in g.top_strategy.value_counts().items()}})
    ranked = q[q.top_strategy.notna()]
    return {
        "fiscal_year": y, "years": [int(v) for v in sorted(d.fiscal_year.unique())],
        "totals": {"companies": int(d.company_id.nunique()), "company_years": len(d), "statement_line_years": len(lines),
                   "sectors": int(d.sector_group.nunique()), "with_ticker": int(d[d.ticker.notna()].company_id.nunique())},
        "year": {"companies": len(q), "non_financial": len(corp), "sector_unknown": int(q.sector_group.isna().sum()),
                 "entity_types": {k: int(v) for k, v in q.entity_type.value_counts().items()},
                 "reliability": {k: int(v) for k, v in q.reliability.value_counts().items()},
                 "with_statement_lines": int((corp.statement_items.str.len() > 0).sum())},
        "vulnerability": {k: levels(q, k) for k in DIMENSIONS},
        "vulnerability_by_year": [{"fiscal_year": int(v), **levels(g, "composite")} for v, g in d.groupby("fiscal_year")],
        "score_histogram": np.histogram(q.composite_score.dropna(), bins=np.arange(0, 101, 5))[0].tolist(),
        "liquidity": {k: int(v) for k, v in corp.liquidity_level.value_counts().items()},
        "first_ranked": {s: {p: int(((ranked.top_strategy == s) & (ranked.top_priority == p)).sum()) for p in ("High", "Medium", "Low")}
                         for s in ("S2", "S3", "S4")},
        "sub_strategies": [{"id": k, "name": a.metadata()["sub_strategies"][k]["name"], "parent": a.metadata()["sub_strategies"][k]["parent"],
                            "status": dict(c)} for k, c in subs.items()],
        "sectors": sectors,
        "largest": [{"company_id": r.company_id, "company_name": r.company_name, "ticker": _text(r.ticker), "sector_group": _text(r.sector_group),
                     "revenue": _num(r.revenue), "composite_level": r.composite_level, "composite_score": _num(r.composite_score)}
                    for r in corp.nlargest(8, "revenue").itertuples()],
    }


@app.get("/api/sub-strategies/{sub_id}/companies")
def recommended_companies(sub_id: str, year: int | None = None):
    """Companies for which the engine recommends a sub-strategy, weakest overall score first."""
    if sub_id not in engine_api.advisor().metadata()["sub_strategies"]:
        raise HTTPException(404, f"Unknown sub-strategy {sub_id!r}")
    y = _year(year)
    d = index()[index().fiscal_year == y]
    d = d[[s.get(sub_id) == "Recommended" for s in d.sub_status]].sort_values(["composite_score", "company_id"], ascending=[False, True])
    return {"fiscal_year": y, "sub_strategy_id": sub_id, "company_ids": d.company_id.tolist()}


@app.get("/api/companies/{company_id}/timeline")
def timeline(company_id: str):
    """Statement totals, filing references and peer medians for every year of a company."""
    a = engine_api.advisor()
    p = a.engine.profiles
    h = p[p.company_id == company_id].sort_values("fiscal_year")
    if h.empty:
        raise HTTPException(404, f"Unknown company_id {company_id!r}")
    own = {x["fiscal_year"]: x for x in a.history(company_id)}
    out = []
    for r in h.to_dict("records"):
        src = a.engine._filed_source(r["user_id"])
        peers = {}
        for k in TIMELINE_INDICATORS:
            b = a.peers.benchmark(k, r["sector_group"], r["fiscal_year"], r["peer_class"], company_id)
            if b:
                q1, med, q3 = np.quantile(b["values"], [.25, .5, .75])
                peers[k] = {"q1": _num(q1), "median": _num(med), "q3": _num(q3), "n": b["n"], "scope": b["scope"], "group": b["group"]}
        nid = r["kap_notification_id"]
        out.append({"fiscal_year": int(r["fiscal_year"]),
                    **{k: _num(r[k]) for k in ("total_assets", "total_liabilities", "short_term_liabilities", "long_term_liabilities",
                                               "equity", "revenue", "net_income")},
                    "company": own[r["fiscal_year"]], "peers": peers, "consolidated": None if pd.isna(r["consolidated"]) else bool(r["consolidated"]),
                    "statement": {"kap_notification_id": None if pd.isna(nid) else int(nid), "url": None if pd.isna(nid) else KAP_URL.format(int(nid)),
                                  "revenue_source": r["revenue_source"], "net_income_source": r["net_income_source"]},
                    "statement_lines": {"source": src["items_source"], "url": src["items_url"]}})
    first = h.iloc[-1]
    return {"company_id": company_id, "company_name": first.company_name, "ticker": _text(first.ticker), "sector_group": _text(first.sector_group),
            "sector_source": _text(first.sector_source), "entity_type": first.peer_class, "monetary_units": "thousand TL", "years": out}


@app.get("/api/{path:path}", include_in_schema=False)
def unknown_api(path: str):
    raise HTTPException(404, f"No such route: /api/{path}")


if STATIC.exists():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def interface(path: str):
    """Unknown paths return the interface, whose router reads the address."""
    f = (STATIC / path).resolve()
    if path and f.is_file() and f.is_relative_to(STATIC):
        return FileResponse(f)
    if not (STATIC / "index.html").exists():
        raise HTTPException(503, "The interface is not built. Run: cd frontend && npm install && npm run build")
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})
