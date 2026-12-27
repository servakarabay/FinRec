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
- [x] 27 tests, 11 verification checks, worked cases

## Not completed, and why
- [ ] True margins of 247 bank, finance and insurance profiles: no revenue line comparable with sales
- [ ] Liquidity and five sub-strategies for all companies: statement lines are not in the bulk data
- [ ] Rerun of Bayesian MF, GMF and NeuMF: code was not uploaded; saved predictions were used
- [ ] Popularity, EASE, ItemKNN, BPR-MF and iALS on the common protocol: no code or predictions
- [ ] Accuracy of sub-strategies: no labels exist
- [ ] Bankruptcy probability: no verified labels exist
- [ ] Evidence that strategies improve finances: needs intervention and outcome data

## Next steps (not implemented)
- Extract current assets, inventory, receivables, borrowings and finance expense in bulk from KAP. This would add most value.
- Expert review of priority points and sub-strategy cut-offs
- Web application on top of `api.py`; report and presentation
