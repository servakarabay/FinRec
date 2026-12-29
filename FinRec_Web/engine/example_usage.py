"""Minimal usage:  python example_usage.py"""
from finrec import FinRecAdvisor, recommend_existing_company, recommend_new_company


def show(r):
    print("\n" + r["headline"])
    print("  vulnerability:", {k: v["level"] for k, v in r["vulnerability"].items()})
    for x in r["recommendations"]:
        print(f"  {x['rank']}. {x['strategy_name']}: {x['priority_level']} "
              f"(priority {x['priority_score']}, suitability {x['suitability_rating']}/5) - {x['urgency']}")


show(recommend_existing_company("C0002", 2025))
show(recommend_new_company({          # hypothetical input
    "company_name": "Hypothetical Co.", "short_term_liabilities": 300, "long_term_liabilities": 200,
    "equity": 250, "revenue": 900, "net_profit": 20, "total_assets": 750}))

a = FinRecAdvisor()
r = a.analyze_company("C0063", 2024)
print("\nSub-strategies:", [x["name"] for x in r["sub_strategies"]["items"] if x["status"] == "Recommended"])
w = a.simulate({"equity_injection": 1_000_000}, company_id="C0063", fiscal_year=2024)     # thousand TL
print("What-if, hypothetical:", w["before"]["vulnerability"]["composite"], "to", w["after"]["vulnerability"]["composite"])
