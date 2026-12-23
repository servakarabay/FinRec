"""Show the ranked strategies of one real company and the financial reasons for each rank.

    python explain.py --user C0002          latest year of the company
    python explain.py --user C0002_2025     one company-year, as in the ratings file
    python explain.py --user C0002 --submission [--cap 0.50]     the history-only model behind submission.csv

The ranking and the reasons come from the FinRec V4 engine (finrec/explain.py). Nothing is trained,
no score is changed and no run is registered. DATA01_preprocessing.py must have been run once."""
import argparse
import re
import sys

from finrec import config as C
from finrec.recommendation_engine import FinRecEngine

RATIOS = {"debt_to_equity": ("Debt-to-Equity", "{:,.2f}"), "net_profit_margin": ("Net Profit Margin", "{:.1%}"),
          "roa": ("ROA", "{:.1%}")}


def resolve(profiles, user):
    """Company ID and fiscal year of a known user ID."""
    m = re.fullmatch(r"(C\d{4})(?:_(\d{4}))?", user.strip().upper())
    if not m:
        raise LookupError(f"'{user}' is not a valid ID; use C0002 or C0002_2025")
    years = sorted(int(y) for y in profiles.fiscal_year[profiles.company_id == m[1]])
    if not years:
        raise LookupError(f"company {m[1]} is not in the data")
    if m[2] and int(m[2]) not in years:
        raise LookupError(f"company {m[1]} has no profile for {m[2]}; available years: {', '.join(map(str, years))}")
    return m[1], int(m[2] or years[-1])


def report(r) -> str:
    f = r["financial_profile"]
    lines = [f"User      {r['company_id']}_{r['fiscal_year']}", f"Company   {r['company_name']}", "Ratios    " + ", ".join(
        f"{name} " + (form.format(f[k]) if f.get(k) is not None else "not available") for k, (name, form) in RATIOS.items())]
    for x in r["recommendations"]:
        score = "no score" if x["priority_score"] is None else f"score {x['priority_score']:.1f}"
        lines += ["", f"{x['rank'] or '-'}. {x['strategy_id']} {x['strategy_name']} | {x['priority_level']} | {score}"]
        lines += ["   - " + t for t in x["reasoning"]]
        if x["priority_adjustments"]:
            lines.append("   - Score adjustment: " + "; ".join(f"{a['reason']} ({a['points']:+.1f})" for a in x["priority_adjustments"]))
    if r["data_quality_warnings"]:
        lines += ["", "Data warnings"] + ["   - " + w for w in r["data_quality_warnings"]]
    return "\n".join(lines + ["", "The ranking is a rule-based reading of reported ratios, not investment advice."])


def main():
    a = argparse.ArgumentParser(description="Explain the FinRec recommendations of one company.")
    a.add_argument("--user", required=True, metavar="ID", help="company (C0002) or company-year (C0002_2025)")
    a.add_argument("--submission", action="store_true", help="explain the history-only model and the business rule behind submission.csv")
    a.add_argument("--cap", type=float, help="with --submission: try another cap, for example 0.50")
    args = a.parse_args()
    user = args.user
    if not (C.PROCESSED / "company_year_profiles.csv").exists():
        sys.exit("Input missing: run setup_data.py and DATA01_preprocessing.py first.")
    engine = FinRecEngine.load()
    try:
        company, year = resolve(engine.profiles, user)
    except LookupError as e:
        sys.exit(f"Error: {e}")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.submission:
        import explain_submission
        try:
            print(explain_submission.report(company, args.cap))
        except (LookupError, FileNotFoundError) as e:
            sys.exit(f"Error: {e}")
        return
    print(report(engine.recommend_existing_company(company, year)))


if __name__ == "__main__":
    main()
