import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finrec import FinRecAdvisor
from finrec import config as C
from finrec import data_preprocessing as D
from finrec.risk_assessment import composite
from finrec.simulation import apply_levers


@pytest.fixture(scope="module")
def adv():
    return FinRecAdvisor()


@pytest.fixture(scope="module")
def filings():
    return D.load_verified_filings()


NEW = dict(company_name="Hypothetical Co.", sector_group="Wholesale and retail trade", fiscal_year=2025,
           short_term_liabilities=420, long_term_liabilities=180, equity=250, revenue=700, net_profit=-35, total_assets=850,
           current_assets=380, cash=30, trade_receivables=190, inventories=150, trade_payables=120, short_term_borrowings=240,
           long_term_borrowings=140, cost_of_sales=560, operating_profit=45, finance_expense=90, operating_cash_flow=-20)


def item(r, i):
    return next(x for x in r["sub_strategies"]["items"] if x["sub_strategy_id"] == i)


# ---------------------------------------------------------------- verified data
def test_filings_are_internally_consistent_and_match_profiles(filings):
    f = filings[filings.revenue.notna()]
    assert (np.abs(f.revenue - f.cost_of_sales - f.gross_profit) <= 2).all()
    raw = D.build_profiles(apply_external=False).set_index("user_id").loc[filings.index]
    ok = filings.net_income.notna() & raw.net_income.notna()
    assert np.allclose(filings.net_income[ok] / 1000, raw.net_income[ok], rtol=1e-6)
    assert (filings.current_assets / 1000 <= raw.total_assets).all()
    assert raw.flag_note_number_revenue.all()


def test_corrections_touch_only_verified_rows_and_keep_originals():
    a, b = D.build_profiles(apply_external=False), D.build_profiles()
    assert (a.user_id == b.user_id).all()
    changed = ~((a.revenue == b.revenue) | (a.revenue.isna() & b.revenue.isna()))
    assert changed.sum() == 13 and (b.revenue_source[changed] == "kap_filing").all()
    pd.testing.assert_series_equal(a.revenue_original, b.revenue_original)
    r = b.set_index("user_id").loc["C0063_2023"]
    assert r.revenue_original == pytest.approx(0.043, abs=1e-6) and r.revenue == pytest.approx(28_762_319.095)


def test_liability_split_adds_up():
    p = D.build_profiles()
    q = p[p.short_term_liabilities.notna()]
    assert len(q) == 3191
    assert np.allclose(q.short_term_liabilities + q.long_term_liabilities, q.total_liabilities, rtol=2e-3, atol=1)


# ---------------------------------------------------------------- layers stay separate
def test_layers_do_not_change_the_ranking(adv):
    for c in ("C0063", "C0002", "C0684"):
        a, e = adv.analyze_company(c, 2025), adv.engine.recommend_existing_company(c, 2025)
        assert [(x["strategy_id"], x["priority_score"]) for x in a["recommendations"]] == \
               [(x["strategy_id"], x["priority_score"]) for x in e["recommendations"]]
    lines = {k: v for k, v in NEW.items() if k not in D_LINES}
    assert adv.analyze_new_company(NEW)["vulnerability"] == adv.analyze_new_company(lines)["vulnerability"]


D_LINES = ("current_assets", "cash", "trade_receivables", "inventories", "trade_payables", "short_term_borrowings",
           "long_term_borrowings", "cost_of_sales", "operating_profit", "finance_expense", "operating_cash_flow")


def test_no_bankruptcy_probability_is_given(adv):
    r = adv.analyze_new_company(NEW)
    assert r["bankruptcy_probability"]["value"] is None
    assert {"vulnerability_score", "suitability_rating", "priority_score"} <= set(r["definitions"])


# ---------------------------------------------------------------- liquidity
def test_liquidity_needs_current_assets(adv):
    r = adv.analyze_new_company(NEW)["liquidity"]
    assert r["level"] == "High" and r["ratios"]["current_ratio"] == pytest.approx(380 / 420, abs=1e-5)
    assert r["ratios"]["quick_ratio"] == pytest.approx(230 / 420, abs=1e-5)
    # v3 used Arena 2025 here; v4 collected that filing, so the case is now a company without current assets
    bare = adv.analyze_new_company({k: v for k, v in NEW.items() if k != "current_assets"})
    assert bare["liquidity"]["status"] == "insufficient_data" and bare["liquidity"]["ratios"] == {}
    assert adv.analyze_company("C0063", 2024)["liquidity"]["ratios"]["current_ratio"] == pytest.approx(1.0196, abs=1e-4)
    assert adv.analyze_company("C0022", 2025)["liquidity"]["status"] == "not_applicable"


# ---------------------------------------------------------------- sub-strategies
def test_sub_strategy_rules(adv):
    r = adv.analyze_new_company(NEW)
    x = item(r, "S3.3")                                    # cover 0.5 and a loss despite operating profit
    assert x["status"] == "Recommended" and x["signals_met"] == 2
    assert r["sub_strategies"]["working_capital_days"]["dso"] == pytest.approx(190 / 700 * 365, abs=1e-3)
    loss = adv.analyze_new_company({**NEW, "operating_profit": -10})
    assert item(loss, "S3.3")["status"] in ("Conditional", "Not indicated") and "Operating profit is positive" in item(loss, "S3.3")["blocked_by"]
    bare = adv.analyze_new_company({k: v for k, v in NEW.items() if k not in D_LINES})
    assert item(bare, "S4.2")["status"] == "Data needed" and "trade_receivables" in item(bare, "S4.2")["missing_fields"]


def test_sub_strategies_follow_parent_need(adv):
    good = adv.analyze_new_company({**NEW, "equity": 900, "short_term_liabilities": 50, "long_term_liabilities": 20,
                                    "short_term_borrowings": 10, "long_term_borrowings": 5, "trade_payables": 20, "total_assets": 970,
                                    "net_profit": 200, "operating_profit": 260, "finance_expense": 5})
    assert not [x for x in good["sub_strategies"]["items"] if x["status"] == "Recommended"]
    neg = adv.analyze_new_company({**NEW, "equity": -50, "total_assets": 550})
    assert item(neg, "S2.4")["status"] == "Recommended" and item(neg, "S2.3")["status"] == "Conditional"
    assert adv.analyze_company("C0022", 2025)["sub_strategies"]["status"] == "not_applicable"


# ---------------------------------------------------------------- peers and trends
def test_peer_group_excludes_the_company_and_uses_the_same_year(adv):
    r = adv.analyze_company("C0063", 2025)
    assert {x["fiscal_year"] for x in r["peer_comparison"]["indicators"]} == {2025}
    assert r["peer_comparison"]["sector_group"] == "Technology and defence"
    assert "C0063" not in {x["company_id"] for x in r["closest_sector_peers"]}
    assert r["trends"]["comparable_from"] == 2023


# ---------------------------------------------------------------- what-if
def test_levers_keep_the_balance_and_match_hand_calculation(adv):
    row = adv.engine.new_inputs(NEW)["row"]
    x, _ = apply_levers(row, {"equity_injection": 100})
    assert (x["equity"], x["total_liabilities"], x["total_assets"]) == (350, 500, 850)
    assert x["debt_to_equity"] == pytest.approx(500 / 350) and x["short_term_liabilities"] == 320
    x, _ = apply_levers(row, {"asset_sale_repayment": 50, "cost_reduction": 75})
    # loss of 35 becomes 40 before tax; tax applies to the positive part only: 40 x 25% = 10
    assert x["net_income"] == pytest.approx(30) and x["total_assets"] == pytest.approx(850 - 50 + 65)
    x, _ = apply_levers(row, {"receivable_days_reduction": 10})
    assert x["items"]["trade_receivables"] == pytest.approx(190 - 700 * 10 / 365)
    rng = np.random.default_rng(1)
    for _ in range(300):
        x, _ = apply_levers(row, {"equity_injection": rng.uniform(0, 150), "asset_sale_repayment": rng.uniform(0, 150),
                                  "debt_to_equity_conversion": rng.uniform(0, 100), "cost_reduction": rng.uniform(-80, 80),
                                  "revenue_growth_pct": rng.uniform(-30, 30)})
        assert x["total_assets"] == pytest.approx(x["total_liabilities"] + x["equity"])
        assert x["short_term_liabilities"] + x["long_term_liabilities"] == pytest.approx(x["total_liabilities"])
    assert row["equity"] == 250                                                        # input is not modified


def test_simulation_direction_and_validation(adv):
    r = adv.simulate({"maturity_extension": 100}, financial_data=NEW)
    assert r["hypothetical"] and r["before"]["vulnerability"] == r["after"]["vulnerability"]
    assert r["before"]["liquidity"]["level"] == "High" and r["after"]["liquidity"]["level"] == "Moderate"
    r = adv.simulate(preset="combined_plan", company_id="C0063", fiscal_year=2024)
    assert r["after"]["vulnerability"]["composite"]["score"] < r["before"]["vulnerability"]["composite"]["score"]
    for bad in ({"equity_injection": -1}, {"magic": 1}, {"equity_injection": 1e9}, {"equity_injection": "5"}, {"inventory_days_reduction": 999}, {}):
        with pytest.raises(ValueError):
            adv.simulate(bad, financial_data=NEW)


def test_baseline_of_simulation_equals_the_analysis(adv):
    a = adv.analyze_company("C0063", 2024)
    b = adv.simulate({"cost_reduction": 1}, company_id="C0063", fiscal_year=2024)["before"]
    assert a["vulnerability"] == b["vulnerability"]
    assert {x["strategy_id"]: x["priority_score"] for x in a["recommendations"]} == {k: v["score"] for k, v in b["priorities"].items()}


# ---------------------------------------------------------------- optimisation
def test_pareto_front_is_exact(adv):
    o = adv.optimize(financial_data=NEW)
    F = np.array([[p["composite_score"], p["capital_effort"], p["operating_effort_points"]] for p in o["pareto_front"]])
    for i, f in enumerate(F):
        d = (F <= f + 1e-9).all(1) & (F < f - 1e-6).any(1)
        assert not d.any()
    b = o["baseline"]
    row = adv.engine.new_inputs(NEW)["row"]
    assert b["composite_score"] == pytest.approx(composite(adv.engine.scorer.vulnerability(row), False)[0], abs=1e-4)
    p = o["balanced_plan"]
    x, _ = apply_levers(row, {"equity_injection": p["equity_injection"], "asset_sale_repayment": p["asset_sale_repayment"],
                              "cost_reduction": p["margin_improvement_points"] / 100 * 700, "tax_rate": 0.0})
    assert x["debt_to_equity"] == pytest.approx(p["debt_to_equity"], rel=1e-4) and x["roa"] == pytest.approx(p["roa"], abs=1e-4)


# ---------------------------------------------------------------- HTTP layer
def test_http_api(adv):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    import api
    c = TestClient(api.app)
    assert c.get("/health").json()["engine_version"] == C.ENGINE_VERSION
    assert any(x["company_id"] == "C0063" for x in c.get("/companies", params={"q": "arena bilgisayar"}).json())
    assert c.get("/companies/C0063/analysis", params={"fiscal_year": 2024}).json()["fiscal_year"] == 2024
    assert c.get("/companies/C9999/analysis").status_code == 404
    assert c.get("/companies/C0063/history").json()[0]["fiscal_year"] == 2020
    r = c.post("/analysis", json=NEW)
    assert r.status_code == 200 and r.json() == json.loads(json.dumps(adv.analyze_new_company(NEW)))
    assert c.post("/analysis", json={**NEW, "revenu": 1}).status_code == 422
    assert c.post("/analysis", json={**NEW, "sector_group": "Space"}).status_code == 422
    assert c.post("/simulate", json={"company": NEW, "levers": {"equity_injection": 50}}).json()["hypothetical"]
    assert c.post("/simulate", json={"company_id": "C0063"}).status_code == 422
    assert len(c.post("/scenarios", json={"company_id": "C0063", "fiscal_year": 2025}).json()["scenarios"]) == 6
    assert c.post("/optimize", json={"company_id": "C0063", "fiscal_year": 2025}).json()["pareto_front"]
    assert c.post("/optimize", json={"company_id": "C0022"}).status_code == 422
    assert set(c.get("/metadata").json()["sub_strategies"]) == set(item_ids())


def item_ids():
    from finrec.substrategies import SUBCATALOG
    return SUBCATALOG
