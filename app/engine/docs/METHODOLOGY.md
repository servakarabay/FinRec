# Methodology

## 1. Ratio definitions (verified)

| Ratio | Definition | Verification |
|---|---|---|
| Debt-to-Equity | (current + non-current **liabilities**) / total equity | assets = equity x (1 + D/E) holds for every testable non-financial profile |
| Net Profit Margin | net profit / revenue | workbook revenue |
| ROA | net profit / **year-end** total assets | same identity |

D/E uses *total liabilities*, including payables, provisions and advances. It is not interest-bearing leverage.

## 2. Original scoring (v1), kept for reproducibility

`rating = min(5, floor(5 (r - 1) / (n - 1)) + 1)`, where r is the adverse rank inside *fiscal year x statement type*
(holding and insurance: all years pooled). S2 uses D/E (higher is worse), S3 uses NPM and S4 uses ROA (lower is worse). Negative equity
and missing ratios receive no rating. This reproduces all 10,296 ratings with zero mismatches.

The direction of each rule is financially sensible, but v1 is purely relative: 20% of companies always receive a 5, even in a
strong year, and loss-making companies can receive a low S3 rating when many peers also lose money.

## 3. Improved scoring (v2.0)

**Vulnerability V (0-100)** is the mid-rank percentile of the ratio, in the adverse direction, inside a frozen reference.

- *Population*: training years only, by peer class (corporate, bank, finance, insurance), excluding sukuk vehicles.
- *Accounting regime*: corporate statements from FY2023 use the FY2023 (IAS 29) reference; earlier years use 2020-2022.
  Financial institutions and insurers were outside IAS 29 and are pooled. On 2024 validation data this choice raised NDCG@3
  from 0.948 to 0.982 and Top-1 accuracy from 75% to 89% against one pooled reference.
- *Overrides*: equity <= 0 gives V = 100 for leverage. A net loss gives V >= 80.
- *Invalid inputs* (note numbers, revenue <= 0 or < 0.1% of assets, zero assets) are treated as missing.

**Bands.** Low < 50 (better than the median peer), Moderate 50-80, High >= 80 (worst quintile, matching a v1 rating of 5).
For FY2023+ companies the High edge equals D/E 1.50, margin -0.9% and ROA -1.2%, so for both earnings ratios it coincides
almost exactly with the break-even line.

**Composite** = 50% leverage + 25% NPM + 25% ROA. NPM and ROA share net profit (Spearman correlation of V: 0.84), so equal
thirds would count earnings twice; see the OECD/JRC handbook on correlated indicators. High if score >= 70, or equity <= 0, or both leverage and
earnings are High. Moderate if score >= 50 or any dimension is High. Leverage and one earnings indicator are required;
otherwise the result is "Insufficient information".

**Sensitivity (2025).** Alternative weights and cuts keep 85-94% of categories. The largest change comes from ranking 2025
companies only against each other (76% unchanged), because that hides the general fall in profitability.

**Suitability** = clip(0.5 + V/20, 1, 5), so that v1 quintile k is centred on k.

v2 agrees with v1 on 81% of S2 ratings in 2025 but only 32% for S3 and 29% for S4. The gap is mostly upward: 2024-2025 earnings were
weaker than in 2023, which a same-year ranking cannot show.

## 4. Priority logic

Adjustments apply only when V >= 50: trend (+/-5 if V moved >= 15 points and years are comparable), net loss for S2 (+5), High
leverage for S3 (+5), asset turnover for S4 (+5 if turnover is weak, -5 if low ROA is margin-driven, from the DuPont
identity ROA = margin x turnover). Adjustments alone never create a High level. Financial institutions are capped at Medium for
S2, estimated ratings are capped at Medium, and sukuk vehicles are not ranked. If all needs are Low, the engine recommends monitoring.

The adjustment sizes are expert judgement, not estimated from outcomes. They lower agreement with the v1 labels (Top-1
89.5% to 83.0%), as expected, because v1 ignores trend, loss interaction and turnover. No available data can show whether they
improve real decisions.

## 5. Model selection

Common protocol: fit on 2020-2023, choose on 2024, report once on 2025. Relevance is a rating >= 4. Ties are averaged over all
consistent orders (McSherry & Najork, 2008). Invalid v1 labels are excluded; results that include them are also in the CSV.
With three items, NDCG@3 is 0.887 for random order and Recall@3 is always 1, so NDCG@1 and Top-1 are the informative metrics.

**A. Current statements available (2025 test, 602 fully rated companies)**

| Model | MAE | RMSE | NDCG@1 | NDCG@3 | Top-1 |
|---|---|---|---|---|---|
| Random / global mean | 1.200 | 1.413 | 0.674 | 0.887 | 0.538 |
| Strategy mean | 1.201 | 1.413 | 0.716 | 0.909 | 0.623 |
| HW4 FM (saved) | 1.049 | 1.269 | 0.647 | 0.871 | 0.483 |
| Hybrid NeuMF (saved) | 0.956 | 1.179 | 0.718 | 0.911 | 0.626 |
| **Rule v2 (selected for ranking)** | 0.634 | 0.865 | **0.941** | **0.982** | **0.899** |
| **Feature-kNN (selected as support)** | **0.545** | 0.787 | 0.928 | 0.978 | 0.871 |
| Feature-FM (new, percentile inputs) | 0.568 | **0.760** | 0.941 | 0.982 | 0.899 |

*Selected:* the rule, because the FM only matches its ranking (difference 0.0000, 95% interval -0.0005 to 0.0005) and the rule is
fully transparent. Feature-kNN is kept because it alone supplies similar companies and usable estimates when a ratio is missing.
NeuMF, Bayesian MF, GMF, MF and the graph work are preserved as coursework but not used for inference. NeuMF, BMF and GMF
have no saved validation predictions, so they are reported for comparison only and could not take part in selection.

**B. Only earlier years available (2025 test)**

| Model | MAE | NDCG@1 | NDCG@3 | Top-1 |
|---|---|---|---|---|
| Persistence (2024 rating) | **0.742** | 0.864 | 0.954 | 0.793 |
| Persistence frozen at 2023 | 1.025 | 0.792 | 0.930 | 0.697 |
| Standard MF (saved) | 1.072 | 0.812 | 0.935 | 0.724 |
| Bayesian MF (saved) | 1.072 | 0.812 | 0.935 | 0.726 |
| **Lagged ridge (selected on 2024)** | 0.909 | **0.872** | 0.956 | 0.799 |

MF-type models saw data to 2023 only, so the fair persistence baseline for them is the frozen one. The ridge was selected on
validation ranking. On the test year its advantage over simple persistence is not significant (95% interval -0.003 to 0.008).

**Label circularity.** v1 labels are a function of the same ratios used as inputs. High accuracy in A shows faithful reproduction
of a scoring rule, not that a strategy works.

## 6. Cold start

| 2025 protocol | Companies | Rule NDCG@3 | kNN NDCG@3 | kNN MAE |
|---|---|---|---|---|
| Company absent from all training years | 118 (317 ratings, 97 fully rated) | 0.985 | 0.983 | 0.553 |
| 5-fold holdout of every company | 714 (1,949 ratings, 602 fully rated) | 0.981 | 0.976 | 0.558 |

Unseen companies are served as well as known ones because no component uses the company ID.

*Missing ratio test (2025).* Hiding a ratio and estimating its rating with kNN cuts error by 34% for S3 and 35% for S4, but by only 9% for
S2. The engine therefore estimates S3 and S4 and never leverage. This rule was set on 2024 data (threshold: 20%).

## 7. Check against later outcomes

This check does not use the synthetic labels. For non-financial companies scored in 2024:

| 2024 band | Net loss in 2025 (ROA band) | Equity <= 0 in 2025 (leverage band) |
|---|---|---|
| Low | 19% (25 of 133) | 0 of 294 |
| Moderate | 39% (77 of 200) | 0 of 165 |
| High | 72% (164 of 227) | 5 of 101 |

The bands separate later outcomes in the expected order (loss AUC 0.75). Part of this is loss persistence, and only five
negative-equity events exist, so this supports the *risk ordering* and says nothing about *strategy effectiveness*.

## 8. Limitations

- Negative equity is always High. This is conservative: Luo et al. (2021) find that many such (US) firms are healthy, so review each case.
- No industry codes: peers mix sectors. This is the most valuable next data addition.
- No cash flow, maturity, interest or interest-bearing debt data: liquidity and debt service are not assessed.
- Bank D/E has a small reference (28 profiles) and bank and insurer margins are unavailable.
- The reference is frozen at FY2023 for a clean test. In production it should be refreshed yearly.
- Some workbook rows mix TL and thousand TL (for example C0240 in 2024). Ratios are unaffected; absolute amounts may be.
- Note-number detection covers revenue below 1,000 TL and financial institutions; larger misreads could remain.

## References

- Luo, H., Liu, I. and Tripathy, N. (2021). A Study on Firms with Negative Book Value of Equity. *International Review of Finance* 21(1), 145-182.
- McSherry, F. and Najork, M. (2008). Computing Information Retrieval Performance Measures Efficiently in the Presence of Tied Scores. *ECIR 2008*.
- OECD and JRC (2008). *Handbook on Constructing Composite Indicators: Methodology and User Guide*.
- Rendle, S. (2010). Factorization Machines. *IEEE ICDM 2010*.
- Schein, A., Popescul, A., Ungar, L. and Pennock, D. (2002). Methods and Metrics for Cold-Start Recommendations. *SIGIR 2002*.
- Soliman, M. (2008). The Use of DuPont Analysis by Market Participants. *The Accounting Review* 83(3), 823-853.
- IFRS Foundation. *Jurisdiction profile: Türkiye* (IAS 29 application and deferral for financial institutions and insurers).
- Akbank T.A.Ş. Unconsolidated financial statements at 31 December 2023, KAP notification 1246216.
- Arena Bilgisayar 2023 revenue: Stockopedia income statement page (secondary source, accessed December 2026).
