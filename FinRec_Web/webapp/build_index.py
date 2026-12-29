"""Run the engine once for every company-year and store the few fields that lists and the overview need.

    python -m webapp.build_index

The index holds copies of engine results only. Company pages never read it: they call the engine live."""
import gzip
import json
import math
from concurrent.futures import ProcessPoolExecutor

from . import ROOT

INDEX = ROOT / "webapp" / "data" / "index.json.gz"
_advisor = None


def _get():
    global _advisor
    if _advisor is None:
        from finrec import FinRecAdvisor
        _advisor = FinRecAdvisor()
    return _advisor


def summarise(a: dict) -> dict:
    """The list-view fields of one engine analysis."""
    p, v = a["financial_profile"], a["vulnerability"]
    ranked = sorted((r for r in a["recommendations"] if r["rank"]), key=lambda r: r["rank"])
    top = ranked[0] if ranked else None
    return {
        "company_id": a["company_id"], "fiscal_year": a["fiscal_year"], "entity_type": a["peer_class"],
        "debt_to_equity": p["debt_to_equity"], "net_profit_margin": p["net_profit_margin"], "roa": p["roa"],
        "asset_turnover": p["asset_turnover"], "negative_equity": p["negative_equity"],
        "total_assets": p["total_assets"], "revenue": p["revenue"], "net_income": p["net_income"],
        **{f"{k}_score": v[k]["score"] for k in v}, **{f"{k}_level": v[k]["level"] for k in v},
        "liquidity_level": a["liquidity"]["level"],
        "top_strategy": top and top["strategy_id"], "top_priority": top and top["priority_level"],
        "top_priority_score": top and top["priority_score"],
        "sub_status": {s["sub_strategy_id"]: s["status"] for s in a["sub_strategies"].get("items", [])},
        "statement_items": sorted(a["statement_lines"]["items"]),
        "reliability": a["data_reliability"]["level"],
    }


def _run(keys):
    a = _get()
    return [summarise(a.analyze_company(c, y)) for c, y in keys]


def build(workers: int = 4) -> list[dict]:
    keys = sorted(_get().engine._by_key)
    step = math.ceil(len(keys) / (workers * 8))
    with ProcessPoolExecutor(workers) as pool:
        parts = pool.map(_run, [keys[i:i + step] for i in range(0, len(keys), step)])
        return [r for part in parts for r in part]


if __name__ == "__main__":
    rows = build()
    INDEX.parent.mkdir(exist_ok=True)
    with gzip.GzipFile(INDEX, "wb", mtime=0) as f:
        f.write(json.dumps(rows, separators=(",", ":")).encode())
    print(f"{len(rows)} company-years written to {INDEX}")
