# Completed / Missing Checklist

## Completed and executed
- [x] Audit of all uploads, including HW3 and the graph package
- [x] Exact reproduction of the original 10,296 ratings and of all HW3 metrics
- [x] kNN, SVD, NMF, MF, BMF, FM, GMF, NeuMF, random walk and DeepWalk on one temporal test set
- [x] Model choice justified with ranking, personalisation, strategy distribution and cold start
- [x] 29 suspicious revenue records checked in the original KAP filings: 13 corrected, 16 confirmed without revenue
- [x] Sector assignment and same-year sector comparison; multi-year trends
- [x] Vulnerability, suitability, priority and bankruptcy probability separated in documents and output
- [x] Liquidity assessment where current assets are known
- [x] 11 sub-strategies with rules, amounts, conditions, alternatives and data requirements
- [x] What-if simulation, six scenarios, exact multi-objective trade-off search
- [x] Base scoring model and final engine reported separately
- [x] Backend: `FinRecAdvisor` and an HTTP API with example requests and responses
- [x] v4: statement lines collected from KAP filings for FY2025 and FY2024, reconciled with the workbook
- [x] v4: sectors checked against KAP's own table; name-inferred sectors marked; renamed companies linked by KAP member ID
- [x] v4: what-if and trade-off assumptions explicit; finance expense no longer read as interest
- [x] v4: ranking of all 2025 companies identical to v3; before/after coverage tables
- [x] v4: every feature run for all 715 companies of 2025 and for the same figures entered as new companies
- [x] 41 tests, 11 verification checks, worked cases

## Not completed, and why
- [ ] True margins of 247 bank, finance and insurance profiles: no revenue line comparable with sales
- [ ] Statement lines for FY2020-2023: collector is ready, about 70 minutes a year at the pace KAP accepts
- [ ] Statement lines in the ranking model: training years 2020-2023 have none, so the gain cannot be tested
- [ ] Interest expense for companies that do not report it in the cash flow statement
- [ ] Rerun of Bayesian MF, GMF and NeuMF: code was not uploaded; saved predictions were used
- [ ] Popularity, EASE, ItemKNN, BPR-MF and iALS on the common protocol: no code or predictions
- [ ] Accuracy of sub-strategies: no labels exist
- [ ] Bankruptcy probability: no verified labels exist
- [ ] Evidence that strategies improve finances: needs intervention and outcome data

## Next step
- Web application on top of `api.py`
- Before public hosting: permission from MKK for KAP figures, login or rate limit
