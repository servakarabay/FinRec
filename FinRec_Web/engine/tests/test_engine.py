import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finrec import config as C
from finrec import data_preprocessing as D
from finrec.evaluation import ranking_per_profile
from finrec.financial_scoring import score_v1
from finrec.recommendation_engine import FinRecEngine
from finrec.risk_assessment import composite


@pytest.fixture(scope="module")
def eng():
    return FinRecEngine.load()


def rec(r, s):
    return next(x for x in r["recommendations"] if x["strategy_id"] == s)


BASE = dict(short_term_liabilities=300, long_term_liabilities=200, equity=500,
            revenue=900, net_profit=60, total_assets=1000)


def test_v1_reproduced_exactly():
    raw = D.load_company_scores()
    v1 = score_v1(raw)
    for s in C.STRATEGIES:
        ok = raw[s].notna()
        assert (v1[s][ok] == raw[s][ok]).all()


def test_recovered_bank_values_match_kap_filing():
    # Akbank unconsolidated 2023 statements, KAP notification 1246216 (thousand TL)
    r = D.build_profiles().query("user_id == 'C0022_2023'").iloc[0]
    assert r.total_assets == pytest.approx(1_789_174_174, rel=1e-6)
    assert r.net_income == pytest.approx(66_478_940, rel=1e-6)


def test_ratio_definitions(eng):
    f = eng.recommend_new_company(BASE)["financial_profile"]
    assert (f["debt_to_equity"], f["roa"]) == (1.0, 0.06)
    assert f["net_profit_margin"] == pytest.approx(60 / 900, abs=1e-6)


def test_leverage_is_monotone(eng):
    v = []
    for liab in np.linspace(10, 5000, 60):
        r = eng.recommend_new_company({**BASE, "short_term_liabilities": liab, "long_term_liabilities": 0,
                                       "total_assets": liab + 500, "net_profit": 0.06 * (liab + 500)})
        v.append(rec(r, "S2")["priority_score"])
    assert np.all(np.diff(v) >= 0)


def test_profitability_is_monotone(eng):
    v = [rec(eng.recommend_new_company({**BASE, "net_profit": n}), "S3")["priority_score"]
         for n in np.linspace(-400, 400, 60)]
    assert np.all(np.diff(v) <= 0)


def test_scale_invariance(eng):
    a = eng.recommend_new_company(BASE)
    b = eng.recommend_new_company({k: 1e6 * v for k, v in BASE.items()})
    assert a["vulnerability"] == b["vulnerability"]


@pytest.mark.parametrize("equity", [0, -50])
def test_non_positive_equity(eng, equity):
    r = eng.recommend_new_company({**BASE, "equity": equity, "total_assets": 500 + equity})
    assert r["vulnerability"]["leverage"]["level"] == "High"
    assert r["financial_profile"]["debt_to_equity"] is None
    assert r["vulnerability"]["composite"]["level"] == "High"


def test_zero_revenue_and_assets(eng):
    r = eng.recommend_new_company({**BASE, "revenue": 0})
    assert r["vulnerability"]["profitability"]["level"] == "Insufficient information"
    assert rec(r, "S3")["priority_level"] != "High"
    r = eng.recommend_new_company({**BASE, "total_assets": 0})
    assert r["vulnerability"]["asset_return"]["level"] == "Insufficient information"


def test_missing_leverage_is_never_low(eng):
    r = eng.recommend_new_company({"net_profit_margin": 0.3, "roa": 0.2})
    assert r["vulnerability"]["composite"]["level"] == "Insufficient information"
    assert rec(r, "S2")["priority_level"] == "Not assessed"


def test_input_validation(eng):
    for bad in ({"equityy": 1}, {**BASE, "revenue": "900"}, {**BASE, "short_term_liabilities": -1},
                {**BASE, "entity_type": "shop"}):
        with pytest.raises(ValueError):
            eng.recommend_new_company(bad)
    with pytest.raises(KeyError):
        eng.recommend_existing_company("C9999", 2025)


def test_every_profile_runs_and_serialises(eng):
    for r in eng.profiles.itertuples():
        res = eng.recommend_existing_company(r.company_id, r.fiscal_year)
        json.dumps(res, allow_nan=False)
        assert all(s["company_id"] != r.company_id for s in res["similar_companies"])
        for x in res["recommendations"]:
            assert not (x["priority_level"] == "High" and x["vulnerability_level"] != "High")


def test_composite_and_tie_metrics():
    assert composite({"S2": np.nan, "S3": 10, "S4": 10})[1] == "Insufficient information"
    m = ranking_per_profile(np.array([[5.0, 1, 1]]), np.array([[3.0, 3, 3]]))
    assert m["Top1_accuracy"][0] == pytest.approx(1 / 3)
    assert ranking_per_profile(np.array([[5.0, 3, 1]]), np.array([[3.0, 2, 1]]))["NDCG@3"][0] == 1
