# FinRec data card

| Field | Value | Homework minimum | Met |
|---|---|---|---|
| Interactions | 10,296 ratings (firm, strategy, fiscal year) | 20,000 | No |
| Users | 800 firms, in 3,606 firm-years | 1,000 | No |
| Items | 3 strategies: S2 Reduce Debt, S3 Improve Profitability, S4 Improve Asset Efficiency | 500 | No |
| Time span | Fiscal year-ends 31 Dec 2020 to 31 Dec 2025, one annual report per firm and year | 8 weeks | Yes, but annual |

**Source.** Annual financial statements from the Public Disclosure Platform (KAP, https://www.kap.org.tr).

**Files.** `data/raw/FinRec_HW4_FM_Model_Data_with_Split.csv` holds the ratings. `03_Code/DATASET.txt` lists every input with its SHA-256.

**What a rating is.** The 1-5 rating is synthetic. It is the adverse rank of one reported ratio within fiscal year and statement type:
debt-to-equity for S2, net profit margin for S3, ROA for S4. Nobody clicked, chose or carried out a strategy. A rating of 4 or 5 counts as relevant.

**Expanded catalog.** The 11 technical sub-strategies of FinRec V4 have a rule-derived state per firm-year (`DATA03`). Six have more than
1,800 training states. Five need statement lines that were collected mainly for FY2024-2025 and have 66 to 78.
These states are not relevance labels and are not added to the 10,296 ratings.

**Known defects** (`EXP04B_flagged_ids.csv`). 496 ratings come from an invalid ratio, 41 firm-years with zero or negative equity have no S2 rating,
138 firm IDs belong to 66 renamed companies, and 26 sukuk vehicles have structural leverage.

**Nothing was invented** to reach the minimum sizes: no firms, interactions, dates, items or issued data.
