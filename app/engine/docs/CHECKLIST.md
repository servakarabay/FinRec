# Completed / Missing Checklist

## Completed and executed
- [x] Technical audit of all uploads
- [x] Exact reproduction of the original 10,296 ratings
- [x] Detection of note-number errors, recovery of bank and finance leverage
- [x] Versioned scoring v2.0, compared with v1
- [x] Vulnerability scores for 3,612 company-years, with sensitivity analysis
- [x] Strategy catalogue with conditions, urgency, actions and limitations
- [x] Common temporal comparison of rule, persistence, kNN, FM, NeuMF, MF, BMF and GMF
- [x] Mode A (existing company), Mode B (new company), history-only outlook
- [x] Cold-start tests on 118 new companies and a 714-company holdout
- [x] 2025 recommendations, explanations and similar companies
- [x] Seven required verification cases plus four more, 11 checks, 13 tests

## Not completed, and why
- [ ] Rerun of Bayesian MF, GMF and NeuMF: code was not uploaded; saved predictions were used
- [ ] HW3 and graph models on the common protocol: no code or predictions were uploaded
- [ ] Sector-adjusted benchmarks: no industry codes in the data
- [ ] Liquidity and debt-service assessment: no cash flow, maturity or interest data
- [ ] Re-extraction of true revenue for the 276 affected profiles from KAP
- [ ] Evidence that strategies improve finances: needs intervention and outcome data

## Proposals (not implemented)
- Add industry codes, then sector-specific references
- Correct the KAP parser, then refresh the reference with 2024-2025
- Expert review of priority weights and action rules
- Streamlit interface on top of the two public functions
