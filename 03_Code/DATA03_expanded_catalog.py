"""DATA03 - State of the 11 V4 sub-strategies for every non-financial firm-year.

The state is what the unchanged V4 rules return for the filed statements of that year:
2 = Recommended, 1 = Consider, 0 = Not indicated or Conditional, empty = the rule could not be evaluated
(Data needed, Not assessed, Not applicable). It is a rule-derived diagnostic state. It is not a rating,
not observed behaviour and not a relevance label, and it is always reported apart from the S2/S3/S4 labels."""
import numpy as np
import pandas as pd

from common import PROCESSED, save_csv, start_run
from finrec import FinRecAdvisor, substrategies

STATES = PROCESSED / "sub_strategy_states.csv"
GRADE = {"Recommended": 2.0, "Consider": 1.0, "Not indicated": 0.0, "Conditional": 0.0}
SUB = list(substrategies.SUBCATALOG)


def main():
    with start_run("DATA03", __file__, "V4 sub-strategy rules on every firm-year") as run:
        a = FinRecAdvisor()
        p, rows = a.engine.profiles, []
        for r in p[p.peer_class == "corporate"].itertuples():
            x = a.engine.existing_inputs(r.company_id, r.fiscal_year)
            res = a.engine.recommend_existing_company(r.company_id, int(r.fiscal_year))
            for i in substrategies.evaluate(x["row"], x["prev"], a.peers, res, r.company_id)["items"]:
                rows.append({"user_id": r.user_id, "company_id": r.company_id, "fiscal_year": r.fiscal_year,
                             "sub_strategy_id": i["sub_strategy_id"], "status": i["status"], "state": GRADE.get(i["status"], np.nan)})
        d = pd.DataFrame(rows)
        d.to_csv(STATES, index=False)
        support = d.dropna(subset=["state"]).pivot_table(index="sub_strategy_id", columns="fiscal_year", values="state", aggfunc="size", fill_value=0).reindex(SUB)
        support["indicated_FY2025"] = d[(d.fiscal_year == 2025) & (d.state > 0)].groupby("sub_strategy_id").size()
        support["name"] = [substrategies.SUBCATALOG[k]["name"] for k in support.index]
        train = support[[y for y in support if isinstance(y, (int, np.integer)) and y <= 2023]].sum(axis=1)
        support["train_firm_years"] = train
        run["other_metrics"] = {"firm_years": d.user_id.nunique(), "items": len(SUB), "items_with_1000_training_states": int((train >= 1000).sum())}
        run["output_path"] = save_csv(support.reset_index(), "DATA03_sub_strategy_support.csv")
    print(support.to_string())


if __name__ == "__main__":
    main()
