import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import collect_kap_line_items as K
from finrec import FinRecAdvisor
from finrec import config as C
from finrec.simulation import DEFAULTS, run_levers
from test_v3 import NEW, item

ITEMS = C.EXTERNAL / "kap_line_items.csv"


@pytest.fixture(scope="module")
def adv():
    return FinRecAdvisor()


@pytest.fixture(scope="module")
def lines():
    return pd.read_csv(ITEMS)


def row(n, label, v, prior="", role="general_role_210015"):
    cell = lambda k, x: f'<td class="taxonomy-context-value col-order-class-{k}"><div><div class="g"{f" title=" + chr(34) + x + chr(34) if x else ""}></div></div></td>'
    return (f'<tr class="{role}-row-{n} data"><td><div class="gwt-Label multi-language-content content-tr" style="x"> {label} </div></td>'
            f'<td class="taxonomy-footnote-cell"><div class="taxonomy-footnote-value"> 7 </div></td>{cell(4, v)}{cell(5, prior)}</tr>')


# ---------------------------------------------------------------- collector
def test_parser_keeps_blank_apart_from_zero_and_ignores_footnotes():
    page = ('<td class="financial-header-title">Sunum Para Birimi</td> <td>1.000 TL</td><td>Finansal Tablo Niteliği</td> <td>Konsolide</td>'
            + row(4, "Nakit ve Nakit Benzerleri", "10") + row(22, "Ticari Alacaklar", "30") + row(40, "Stoklar", "") + row(49, "Diğer Dönen Varlıklar", "5")
            + row(52, "ARA TOPLAM", "50") + row(55, "TOPLAM DÖNEN VARLIKLAR", "50") + row(73, "Ticari Alacaklar", "999")
            + row(129, "TOPLAM VARLIKLAR", "1000") + row(132, "Kısa Vadeli Borçlanmalar", "0"))
    rec = K.parse(page)
    d, zero = K.extract(rec, 3)
    assert K.unit(rec["unit"]) == (1000.0, "TL") and rec["nature"] == "Konsolide"
    assert d["trade_receivables"] == 30                    # the non-current line with the same label is not used
    assert "inventories" not in d and zero == []           # 10 + 30 + 5 is not 50, so the blank stays unknown
    assert d["current_borrowings"] == 0 and "short_term_borrowings" not in d       # explicit zero kept; one part unknown
    d, zero = K.extract(K.parse(page.replace('title="5"', 'title="10"')), 3)
    assert d["inventories"] == 0 and "inventories" in zero                          # the section adds up without it


def test_expense_signs_and_restatement_factor():
    d, flags = {"finance_expense": 40.0, "cost_of_sales": -70.0}, []
    K.expenses_positive(d, flags)
    assert d == {"cost_of_sales": 70.0} and flags == ["finance_expense_sign_unclear"]
    q = pd.Series({"total_assets": 1000.0, "equity": 400.0, "short_term_liabilities": 500.0, "long_term_liabilities": 100.0, "revenue": np.nan, "net_income": 9.0})
    s = {k: v * 1309 for k, v in q.items() if v == v and k != "net_income"}
    assert K.common_factor(s, q) is None                   # amounts below 1 million TL are too coarse to compare
    q, s = q * 1e3, {k: v * 1e3 for k, v in s.items()}
    assert K.common_factor(s, q) == pytest.approx(1.309)
    assert K.common_factor({**s, "equity": s["equity"] * 1.02}, q) is None          # reclassified or corrected: not used


def test_values_a_filing_gets_wrong_become_missing():
    d = {"cost_of_sales": 70e3, "inventories": 5e3, "current_borrowings": 1e3, "current_portion_of_long_term_borrowings": 2e3, "short_term_borrowings": 3e3,
         "short_term_liabilities": 9e3, "long_term_borrowings": 8e3, "long_term_liabilities": 7e3}
    flags = []
    K.drop_filing_errors(d, {"cost_of_sales": 70e3, "current_borrowings": 1e3, "inventories": 4e3}, flags)
    assert set(d) == {"inventories", "current_portion_of_long_term_borrowings", "short_term_liabilities", "long_term_liabilities"}
    assert sorted(flags) == ["cost_of_sales_repeats_prior_year", "current_borrowings_repeats_prior_year", "long_term_borrowings_exceeds_section_total"]


# ---------------------------------------------------------------- collected data
def test_lines_agree_with_dataset_and_with_hand_verified_filings(adv, lines):
    use = lines[lines.usable].set_index("user_id")
    p = adv.engine.profiles.set_index("user_id").loc[use.index]
    for k in ("total_assets", "equity"):
        assert np.allclose(use[k] / 1000, p[k], rtol=6e-3, atol=2)
    assert use.currency.isin(["TL", "TRY"]).all() and (use.cost_of_sales.dropna() >= 0).all() and (use.finance_expense.dropna() >= 0).all()
    hand = adv.engine.filings
    both = use.index.intersection(hand.index)
    assert len(both) == 29
    for k in ("current_assets", "cash", "trade_receivables", "inventories", "trade_payables", "long_term_borrowings", "cost_of_sales",
              "operating_profit", "finance_expense", "operating_cash_flow"):
        a, b = use.loc[both, k], hand.loc[both, k]
        ok = a.notna() & b.notna()
        assert np.allclose(a[ok], b[ok], rtol=1e-6, atol=2), k
    a, b = use.loc[both, "current_borrowings"], hand.loc[both, "short_term_borrowings"]
    ok = a.notna() & b.notna()                             # v3 had read this line without the current portion of long-term loans
    assert ((np.abs(a[ok] - b[ok]) <= 2) | (np.abs(use.loc[both, "short_term_borrowings"][ok] - b[ok]) <= 2)).all()


def test_ranking_is_identical_to_v3(adv):
    old = pd.read_csv(C.PREVIOUS / "engine_v3" / "ranking_2025.csv").set_index("company_id")
    for c in old.index[::12]:
        r = adv.engine.recommend_existing_company(c, 2025)
        for x in r["recommendations"]:
            for k in ("rank", "priority_level", "priority_score", "suitability_rating"):
                o = old.loc[c, f"{x['strategy_id']}_{k}"]
                assert (pd.isna(o) and x[k] is None) or o == pytest.approx(x[k]) if not isinstance(o, str) else o == x[k]


def test_missing_lines_stay_missing(adv, lines):
    r = adv.analyze_company("C0063", 2025)
    assert r["statement_lines"]["source"] == "kap_filing_collected" and r["statement_lines"]["source_url"].startswith("https://kap.org.tr/")
    assert r["liquidity"]["status"] == "assessed"
    have = set(lines[lines.usable].user_id) | set(adv.engine.filings.index)
    p = adv.engine.profiles
    bare = p[(p.peer_class == "corporate") & (p.fiscal_year == 2021) & ~p.user_id.isin(have)].iloc[0]
    r = adv.analyze_company(bare.company_id, 2021)
    assert r["statement_lines"]["items"] == {} and r["liquidity"]["status"] == "insufficient_data"
    assert item(r, "S4.2")["status"] in ("Data needed", "Not applicable") and item(r, "S4.2")["relevance"] is None


# ---------------------------------------------------------------- interest is not finance expense
def test_finance_expense_is_never_used_as_interest(adv):
    r = adv.analyze_new_company(NEW)
    f = r["financing"]
    assert f["finance_expense"] == 90 and f["interest_expense"] is None and f["interest_to_year_end_borrowings"] is None
    assert "finance expense" in item(r, "S2.2")["signals"][1]["description"]
    r = adv.analyze_new_company({**NEW, "interest_expense": 20})
    assert r["financing"]["operating_profit_to_interest_expense"] == pytest.approx(45 / 20)
    s = item(r, "S2.2")["signals"][1]                      # interest is covered 2.25 times although finance expense is not
    assert "interest expense" in s["description"] and s["met"] is False
    assert r["recommendations"] == adv.analyze_new_company(NEW)["recommendations"]


def test_client_money_sectors_have_no_working_capital_advice(adv):
    r = adv.analyze_new_company({**NEW, "sector_group": "Brokerage houses"})
    assert {item(r, s)["status"] for s in ("S4.1", "S4.2", "S4.3")} == {"Not applicable"}


# ---------------------------------------------------------------- what-if assumptions
def test_interest_saving_needs_a_stated_rate_and_counts_only_borrowings(adv):
    x = adv.engine.new_inputs(NEW)["row"]                  # borrowings 240 + 140
    a, notes, cash = run_levers(x, {"equity_injection": 100})
    assert a["net_income"] == -35 and any("No interest saving" in n for n in notes) and cash["of_which_borrowings"] == 100
    b, _, cash = run_levers(x, {"equity_injection": 400, "interest_rate": 0.10})
    assert cash["of_which_borrowings"] == 380 and b["net_income"] == pytest.approx(-35 + 38 - 0.25 * 3)
    assert b["items"]["short_term_borrowings"] == b["items"]["long_term_borrowings"] == 0
    row_ = adv.engine.new_inputs({k: v for k, v in NEW.items() if "borrowings" not in k})["row"]
    c, notes, _ = run_levers(row_, {"equity_injection": 100, "interest_rate": 0.10})
    assert c["net_income"] == -35 and any("was not used" in n for n in notes)


def test_asset_sale_gain_tax_and_balance(adv):
    x = adv.engine.new_inputs({**NEW, "net_profit": 20})["row"]
    a, _, cash = run_levers(x, {"asset_sale_repayment": 60, "asset_sale_gain_pct": 20})
    assert a["net_income"] == pytest.approx(20 + 10 * 0.75) and cash["tax_on_extra_result"] == pytest.approx(2.5)
    assert a["total_assets"] == pytest.approx(850 - 50 - 2.5) and a["total_liabilities"] == 540
    loss, _, cash = run_levers(x, {"asset_sale_repayment": 60, "asset_sale_gain_pct": -25})
    assert loss["net_income"] == pytest.approx(0) and cash["tax_on_extra_result"] == 0
    rng = np.random.default_rng(3)
    for _ in range(300):
        y, _, _ = run_levers(x, {"asset_sale_repayment": rng.uniform(0, 200), "asset_sale_gain_pct": rng.uniform(-50, 80), "interest_rate": rng.uniform(0, 1),
                                 "equity_injection": rng.uniform(0, 200), "debt_to_equity_conversion": rng.uniform(0, 150), "cost_reduction": rng.uniform(-50, 50)})
        assert y["total_assets"] == pytest.approx(y["total_liabilities"] + y["equity"])
        assert y["short_term_liabilities"] + y["long_term_liabilities"] == pytest.approx(y["total_liabilities"])
        assert min(y["items"]["short_term_borrowings"], y["items"]["long_term_borrowings"], y["short_term_liabilities"], y["long_term_liabilities"]) >= -1e-9


def test_every_scenario_lists_its_assumptions(adv):
    r = adv.simulate({"equity_injection": 50, "tax_rate": 0.2}, financial_data=NEW)
    a = {x["topic"]: x for x in r["standing_assumptions"]}
    assert set(a) == set(DEFAULTS) == {"tax", "debt_repayment", "interest", "asset_sale", "equity_injection", "cash"}
    assert a["tax"]["set_by_user"] == {"tax_rate": 0.2} and r["cash_effects"]["new_equity_received"] == 50
    for bad in ({"equity_injection": 5, "interest_rate": 45}, {"asset_sale_repayment": 5, "asset_sale_gain_pct": -95}):
        with pytest.raises(ValueError):
            adv.simulate(bad, financial_data=NEW)
    o = adv.optimize(financial_data=NEW)
    assert all(p["repayment_exceeds_borrowings"] == (p["equity_injection"] + p["asset_sale_repayment"] > 380 + 1e-6) for p in o["pareto_front"])


# ---------------------------------------------------------------- identity and API
def test_sector_sources_are_labelled(adv):
    s = pd.read_csv(C.EXTERNAL / "company_sectors.csv")
    assert (s.sector_source == "kap_official").sum() > 590
    assert s[s.sector_source == "inferred_from_company_name"].kap_detail_sector.notna().sum() >= 0
    named = s[s.sector_source == "inferred_from_company_name"].company_id.iloc[0]
    y = int(adv.engine.profiles.query("company_id == @named").fiscal_year.max())
    assert any("inferred from the company name" in n for n in adv.analyze_company(named, y)["data_reliability"]["notes"])


def test_renamed_company_is_linked_by_member_id(adv):
    o = adv.other_names("C0388")                           # Konfrut Gida became Konfrut Tarim
    assert o and "KONFRUT TARIM" in o[0]["company_name"] and o[0]["evidence_url"] is None or o[0]["evidence_url"].startswith("https://kap.org.tr/")
    h = adv.history("C0388", include_other_names=True)
    assert [x["fiscal_year"] for x in h] == sorted({x["fiscal_year"] for x in h}) and len(h) > len(adv.history("C0388"))


def test_new_http_endpoints(adv, monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    import api
    c = TestClient(api.app)
    cov = {x["fiscal_year"]: x for x in c.get("/coverage").json()["non_financial_companies"]}
    assert cov[2025]["with_statement_lines"] > 11
    assert 2025 in c.get("/companies", params={"q": "arena bilgisayar"}).json()[0]["statement_line_years"]
    r = c.post("/simulate", json={"company": NEW, "levers": {"equity_injection": 50, "interest_rate": 0.4}}).json()
    assert r["cash_effects"]["of_which_borrowings"] == 50 and len(r["standing_assumptions"]) == 6
    r = c.post("/analysis", json={**NEW, "interest_expense": 60})
    assert r.status_code == 200 and json.loads(r.text)["financing"]["interest_expense"] == 60
    assert c.get("/companies/C0388/history", params={"include_other_names": True}).status_code == 200
    assert c.get("/metadata").json()["simulation_assumptions"]
