"""The web layer must show engine results unchanged:  python -m pytest webapp/tests -q"""
import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from webapp import ENGINE, ROOT
from webapp.build_index import summarise
from webapp.server import app, engine_api, index

c = TestClient(app)
T = {"company_id": "C0063", "fiscal_year": 2024}


def test_index_equals_live_engine():
    keep = ["company_id", "fiscal_year"]
    rows = index().sample(150, random_state=1)
    for r in rows[keep].itertuples():
        live = json.loads(json.dumps(summarise(engine_api.advisor().analyze_company(r.company_id, r.fiscal_year))))
        saved = json.loads(index()[(index().company_id == r.company_id) & (index().fiscal_year == r.fiscal_year)].to_json(orient="records", double_precision=12))[0]
        for k, v in live.items():
            assert saved[k] == (pytest.approx(v, rel=1e-9) if isinstance(v, float) else v), (r, k)


def test_overview_matches_published_outputs():
    o = c.get("/api/overview?year=2025").json()
    assert o["totals"]["companies"] == 801 and o["totals"]["company_years"] == 3612 and o["year"]["companies"] == 715
    import pandas as pd
    s = pd.read_csv(ENGINE / "outputs" / "19_sub_strategy_status_summary.csv").set_index("sub_strategy_id")
    for x in o["sub_strategies"]:
        for k, v in x["status"].items():
            assert s.loc[x["id"], k] == v
    r = pd.read_csv(ENGINE / "outputs" / "recommendations_2025.csv")
    top = r[r["rank"] == 1].groupby("strategy_id").size()
    assert {k: sum(v.values()) for k, v in o["first_ranked"].items()} == top.to_dict()


def test_engine_routes_are_unchanged():
    assert c.get("/api/engine/health").json()["engine_version"] == "v4.0"
    saved = json.loads((ENGINE / "outputs/api_examples/simulate_response.json").read_text(encoding="utf-8"))
    sent = json.loads((ENGINE / "outputs/api_examples/simulate_request.json").read_text(encoding="utf-8"))
    assert c.post("/api/engine/simulate", json=sent).json() == saved


def test_plan_opened_in_the_simulator_gives_the_same_result():
    o = c.post("/api/engine/optimize", json=T).json()
    rev = c.get("/api/engine/companies/C0063/analysis?fiscal_year=2024").json()["financial_profile"]["revenue"]
    for p in (o["balanced_plan"], o["least_effort_to_moderate"], o["least_effort_to_low"]):
        lev = {"equity_injection": p["equity_injection"], "asset_sale_repayment": p["asset_sale_repayment"], "cost_reduction": p["margin_improvement_points"] / 100 * rev, "tax_rate": 0}
        a = c.post("/api/engine/simulate", json={**T, "levers": lev}).json()["after"]
        assert a["vulnerability"]["composite"]["score"] == pytest.approx(p["composite_score"], abs=0.11)
        assert a["ratios"]["debt_to_equity"] == pytest.approx(p["debt_to_equity"], rel=1e-4)


def test_timeline_has_sources_and_peer_medians():
    t = c.get("/api/companies/C0063/timeline").json()
    assert [y["fiscal_year"] for y in t["years"]] == list(range(2020, 2026))
    y = t["years"][4]
    assert y["statement"]["url"] == "https://kap.org.tr/tr/Bildirim/1392338"
    a = c.get("/api/engine/companies/C0063/analysis?fiscal_year=2024").json()["peer_comparison"]["indicators"][0]
    assert y["peers"]["debt_to_equity"]["median"] == pytest.approx(a["peer_median"], abs=1e-5)


def test_recommended_companies_match_the_engine():
    subs = {x["id"]: x["status"] for x in c.get("/api/overview?year=2024").json()["sub_strategies"]}
    for k, status in subs.items():
        ids = c.get(f"/api/sub-strategies/{k}/companies?year=2024").json()["company_ids"]
        assert len(ids) == len(set(ids)) == status.get("Recommended", 0)
        live = engine_api.advisor().analyze_company(ids[0], 2024)["sub_strategies"]["items"]
        assert next(x["status"] for x in live if x["sub_strategy_id"] == k) == "Recommended"


def test_errors_and_paths():
    assert c.get("/api/overview?year=1999").status_code == 404
    assert c.get("/api/companies/none/timeline").status_code == 404
    assert c.post("/api/engine/simulate", json={"company_id": "C0022", "levers": {"equity_injection": 1}}).status_code == 422
    assert c.get("/api/sub-strategies/S9.9/companies").status_code == 404
    assert c.get("/api/none").status_code == 404
    page = c.get("/company/C0063/health")
    assert page.status_code == 200 and "FinRec" in page.text
    assert "advisor" not in c.get("/..%2fserver.py").text


def test_engine_files_are_the_delivered_v4():
    for line in (ROOT / "webapp" / "engine_v4.sha256").read_text().splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((ENGINE / name).read_bytes()).hexdigest() == digest, name
