# Phase 1: Technical Audit

## Inventory

| Method | Evidence in the uploads | Protocol | Unseen companies? |
|---|---|---|---|
| Rule-based v1 ratings | Ratings only; no generating code | n/a | No: needs the full same-year peer group |
| KNNBasic cosine / Pearson, SVD, NMF (HW3) | Notebook, data and report (second upload); reported metrics reproduced exactly | Random 80/20 on company-year IDs | No |
| Standard MF | Notebook, predictions, metrics | Temporal | Fallback to strategy bias |
| Factorization Machine (HW4) | Notebook, predictions, metrics | Temporal | Technically yes, weak |
| Bayesian MF, GMF, hybrid NeuMF | 2025 predictions and metrics; **no code** | Temporal | Not verifiable |
| Popularity, EASE, ItemKNN, BPR-MF, iALS, Persistence, Explicit-MF, FinRec-FM | Metrics in the project table only | Temporal, binary relevance, 345 test users | Not verifiable |
| Graph package | Nodes, edges, matrices and preparation script (second upload). Its README states that **random walk and DeepWalk were not run** | Temporal | No node for new companies |
| Content-based, Jaccard | Nothing in the uploads | n/a | n/a |

No trained weights were saved for any model. The uploaded `financial_scoring.py` cannot run: it needs
`FinRec_HW4_FM_Model_Data.csv` and `FinRec_HW4_Financial_Features_UNLABELED.csv`, which were not uploaded.

**Comparability.** MF, FM, BMF, GMF and NeuMF share one test set and are comparable. Original HW3 results (random split)
and the project table (binary relevance, different users) must not be placed in the same ranking. HW3 models, random walk and DeepWalk were
therefore re-run on the common protocol (METHODOLOGY section 5).

## Critical finding: footnote numbers were read as financial amounts

In KAP tables a "note reference" column sits beside the amounts. For 276 company-years the *revenue* cell holds that
note number.

| Example | Dataset | Reality |
|---|---|---|
| Akbank 2023 | revenue 41, D/E 0.0000004, NPM 1,621,438 | note 41; D/E is about 7.5 |
| Arena Bilgisayar 2023 | revenue 0.043 thousand TL, NPM exactly 100% | revenue of TL 28,762,319,095 and net profit of TL 228,902,979 (KAP filing 1248965) |

- All 247 bank, finance and insurance profiles that show a revenue figure are affected, plus 29 general companies.
- For banks and finance companies both liability cells are also note numbers, so D/E is void.
- **496 of 10,296 original ratings (4.8%) were computed from invalid ratios**: 226 for S2, 265 for S3 and 5 for S4.
  Of the S3 labels, 255 rest on a note number and 10 on real but immaterial revenue (below 0.1% of assets).

**Correction.** Net income and assets can be recovered exactly (net income = NPM x revenue; assets = net income / ROA),
which restores D/E for 229 bank and finance profiles. For Akbank 2023 this returns total assets of 1,789,174,174 and net
profit of 66,478,940 thousand TL, **identical to the filed KAP statements** (notification 1246216). Bank, finance and insurance margins cannot
be recovered and are set to missing. For the 29 general companies the original filings were read: 13 revenues were corrected and 16 filings show no
current-year revenue (METHODOLOGY section 9). Original files and ratings are untouched.

## Other inconsistencies

1. **Holding and insurance ratings pool 2020-2025**, so training-year ratings use future years.
2. **v1 cannot score one new company**: it is a rank within a same-year peer group.
3. **IAS/TMS 29** applies from FY2023 for non-financial companies. The median D/E of the dataset of general companies falls from
   0.90 (2022) to 0.64 (2023), a break that coincides with the restatement and should not be read as debt repayment.
4. **Sukuk issuance vehicles** (111 profiles) have about 50 thousand TL of equity and D/E up to 358,497. The status
   report's Case 2 (C0238) is one of them; its leverage is structural.
5. **Rating error hid the ranking failure.** HW4 FM ranks S3 first for 98% of companies and scores below random order
   (NDCG@1 0.647 against 0.674). NeuMF equals "always recommend S2" (NDCG@3 0.911 against 0.909).
6. The uploaded script's percentile check (`ceil(5 x rank / n)`) reproduces about 98% of ratings. The exact rule is
   below and reproduces 100%.
7. In the project table some numbers lost their decimal point (for example 34979 for 34.979), and the FM gain is stored as a
   raw difference where a percentage is expected. The FM gain interval includes zero.
8. Albaraka Türk (C0043, six years) is in the workbook but not in the ratings file. It is now covered.
9. The package README names `plot_mf_fm_visualizations.py`; the file is called `visualizations.py`.

## What was missing

New-company inference, a fixed scoring reference, a risk profile, explanations, an insufficient-data state, ranking
evaluation, saved artifacts and one integrated engine. All are now implemented.
