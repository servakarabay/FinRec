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
For FY2023+ companies the High edge equals D/E 1.50, margin -1.0% and ROA -1.3%, so for both earnings ratios it coincides
almost exactly with the break-even line.

**Composite** = 50% leverage + 25% NPM + 25% ROA. NPM and ROA share net profit (Spearman correlation of V: 0.84), so equal
thirds would count earnings twice; see the OECD/JRC handbook on correlated indicators. High if score >= 70, or equity <= 0, or both leverage and
earnings are High. Moderate if score >= 50 or any dimension is High. Leverage and one earnings indicator are required;
otherwise the result is "Insufficient information".

**Sensitivity (2025).** Alternative weights and cuts keep 86-94% of categories. The largest change comes from ranking 2025
companies only against each other (77% unchanged), because that hides the general fall in profitability.

**Suitability** = clip(0.5 + V/20, 1, 5), so that v1 quintile k is centred on k.

v2 agrees with v1 on 81% of S2 ratings in 2025 but only 32% for S3 and 29% for S4. The gap is mostly upward: 2024-2025 earnings were
weaker than in 2023, which a same-year ranking cannot show.

## 4. Priority logic

Adjustments apply only when V >= 50: trend (+/-5 if V moved >= 15 points and years are comparable), net loss for S2 (+5), High
leverage for S3 (+5), asset turnover for S4 (+5 if turnover is weak, -5 if low ROA is margin-driven, from the DuPont
identity ROA = margin x turnover). Adjustments alone never create a High level. Financial institutions are capped at Medium for
S2, estimated ratings are capped at Medium, and sukuk vehicles are not ranked. If all needs are Low, the engine recommends monitoring.

The adjustment sizes are expert judgement, not estimated from outcomes. They lower agreement with the v1 labels (Top-1
89.6% to 85.8%), as expected, because v1 ignores trend, loss interaction and turnover. No available data can show whether they
improve real decisions.

## 5. Model selection

Common protocol: fit on 2020-2023, choose on 2024, report once on 2025. Relevance is a rating >= 4. Ties are averaged over all
consistent orders (McSherry & Najork, 2008). Invalid v1 labels are excluded. With three items, NDCG@3 is 0.887 for random order and
Recall@3 is always 1, so NDCG@1 and Top-1 are the informative metrics. All rows below use the same 602 fully rated 2025 companies.
Full table: `outputs/16_all_models_common_protocol.csv`.

**A. Current-year ratios available**

| Model | MAE | RMSE | NDCG@1 | NDCG@3 | Top-1 | Unseen NDCG@3 | Top-1 share S2 / S3 / S4 |
|---|---|---|---|---|---|---|---|
| Random / global mean | 1.200 | 1.413 | 0.674 | 0.887 | 0.538 | 0.892 | even |
| Strategy mean | 1.201 | 1.413 | 0.716 | 0.909 | 0.623 | 0.922 | 100 / 0 / 0 |
| HW4 FM (saved) | 1.049 | 1.269 | 0.647 | 0.871 | 0.483 | 0.878 | 1 / 98 / 1 |
| Hybrid NeuMF (saved) | 0.956 | 1.179 | 0.718 | 0.911 | 0.626 | 0.922 | 98 / 1 / 1 |
| **Rule v2 (selected for ranking)** | 0.630 | 0.859 | **0.942** | **0.982** | **0.900** | 0.984 | 33 / 32 / 35 |
| **Feature-kNN (selected as support)** | **0.540** | 0.781 | 0.929 | 0.978 | 0.873 | **0.985** | 35 / 28 / 37 |
| Feature-FM (percentile inputs) | 0.565 | **0.756** | 0.942 | 0.982 | 0.900 | 0.985 | 34 / 34 / 32 |

**B. History only (no current-year ratios)**

| Model | MAE | NDCG@1 | NDCG@3 | Top-1 | Unseen NDCG@3 | Information |
|---|---|---|---|---|---|---|
| **Lagged ridge (selected on 2024)** | 0.908 | **0.871** | **0.956** | **0.797** | 0.953 | 2024 ratios |
| Persistence | **0.742** | 0.864 | 0.954 | 0.793 | 0.948 | 2024 rating |
| Bayesian MF (saved) | 1.072 | 0.812 | 0.935 | 0.726 | 0.905 | 2020-2023 |
| Standard MF (saved) | 1.072 | 0.812 | 0.935 | 0.724 | 0.922 | 2020-2023 |
| HW3 NMF | 1.077 | 0.802 | 0.932 | 0.710 | 0.922 | 2020-2023 |
| HW3 user-kNN, cosine | 1.149 | 0.798 | 0.931 | 0.706 | 0.922 | 2020-2023 |
| Persistence frozen at 2023 | 1.025 | 0.792 | 0.930 | 0.697 | 0.922 | 2020-2023 |
| GMF (saved) | 1.089 | 0.794 | 0.929 | 0.694 | 0.892 | 2020-2023 |
| Random walk with restart | 1.210 | 0.786 | 0.928 | 0.688 | 0.922 | 2020-2023 |
| HW3 user-kNN, Pearson | 1.140 | 0.790 | 0.927 | 0.687 | 0.922 | 2020-2023 |
| DeepWalk | 1.163 | 0.758 | 0.919 | 0.659 | 0.922 | 2020-2023 |
| HW3 SVD | 1.144 | 0.713 | 0.903 | 0.605 | 0.922 | 2020-2023 |

The value 0.922 for unseen companies is the strategy average: these models know nothing about a company without a node or ID.
Random walk scores and DeepWalk similarities are not ratings; their MAE uses one linear map fitted on training data. The ridge has more recent
information than the 2020-2023 group, so the fair baseline for that group is persistence frozen at 2023. None of the HW3 or graph models
beats it by a significant margin; SVD and DeepWalk are significantly worse (`outputs/18_benchmark_bootstrap.csv`). The ridge does not
beat simple persistence significantly either (95% interval -0.004 to 0.008).

### How HW3 and the graph work were made comparable

- *HW3 reproduction.* The original settings and random 80/20 split were re-run and give the reported RMSE and MAE exactly
  (`outputs/14_hw3_original_protocol_reproduction.csv`). Those numbers are **not** comparable with the tables above: the split mixes
  years, and each "user" is a company-year, so other ratings of the same statement are in training.
- *Common protocol.* A company-year ID never reappears in 2025. The models were therefore re-keyed on the company, with the mean
  2020-2023 rating per strategy. HW3 hyperparameters were kept.
- *Graph.* The graph package prepared nodes, edges and matrices, but its README states that random walks and DeepWalk were not run. Both
  were implemented here on the company-strategy graph. Edge type, restart rate, popularity correction, dimension and window were chosen on 2024
  (`outputs/15_graph_validation_grid.csv`). DeepWalk scores are averaged over three seeds.
- *Still not comparable.* The project table with Popularity, EASE, ItemKNN, BPR-MF and iALS (binary relevance, 345 users): no code or
  predictions exist. BMF, GMF and NeuMF have saved 2025 predictions but no code or validation predictions, so they could not take part in
  selection and are shown for reference.

### Why the final engine uses a rule and not a neural or graph model

1. **The need for a strategy follows from this year's ratios, not from identity.** Matrix factorization, SVD, NMF, GMF, random walk and DeepWalk
   describe a company by a stored ID. When a company moves from profit to loss, the ID stays the same and the recommendation is late.
2. **Three items leave almost no collaborative signal.** Similarity between companies is computed from at most three numbers, which
   carry no more than the ratings themselves. Latent dimensions of 20 or more cannot find structure that is not there.
3. **The graph loses the level of the need.** The company-strategy graph has three hubs. Every path of two steps joins nearly all companies,
   so embeddings become similar (between-company spread 0.17 to 0.46 rating points, against 1.28 for the rule). In the binary graph 163
   companies have no edge at all, exactly those without a strong need.
4. **Rating error rewards averages.** HW4 FM and NeuMF have moderate MAE but give 98% of companies the same first strategy. NeuMF's
   ranking does not differ significantly from always recommending Reduce Debt (difference 0.0015, interval -0.0010 to 0.0040).
5. **New companies need no retraining.** Rule and feature models score them as well as known ones.

*Selected:* the rule, because Feature-FM only matches its ranking (difference -0.0001, interval -0.0008 to 0.0007) and the rule is
transparent and monotone. Feature-kNN is kept because it supplies similar companies and usable estimates when a ratio is missing. It is
also the graph idea in a form that works here: neighbours are linked by current financial profile instead of past ratings.

**Label circularity.** v1 labels are a function of the same ratios used as inputs. High accuracy in A shows faithful reproduction
of a scoring rule, not that a strategy works. It also gives the rule an inherent advantage, because it has the same form as the label.

### Base scoring model and final engine, reported separately

579 companies of 2025 that the engine ranks completely (`outputs/17_base_model_vs_final_engine.csv`):

| Output | NDCG@1 | NDCG@3 | Top-1 | Top-1 share S2 / S3 / S4 | Rows with ties |
|---|---|---|---|---|---|
| Base scoring model (rule v2) | 0.940 | 0.981 | 0.896 | 31 / 33 / 36 | 20% |
| **Final engine (priority order used in the product)** | 0.919 | 0.975 | 0.858 | 32 / 34 / 34 | 1% |

**The figures to quote for the product are those of the final engine.** The difference in NDCG@3 is 0.006 (interval 0.004 to 0.009). It is
the price of using trend, repeated losses and turnover, which the original ratings ignore. Whether these adjustments improve decisions
cannot be tested without outcome data. Engine v2 reported 0.904 and 0.830 for the final order; that table capped scores at 5 before
ranking and so created artificial ties. The values above use the real order.

## 6. Cold start

| 2025 protocol | Companies | Rule NDCG@3 | kNN NDCG@3 | kNN MAE |
|---|---|---|---|---|
| Company absent from all training years | 118 (317 ratings, 97 fully rated) | 0.985 | 0.983 | 0.551 |
| 5-fold holdout of every company | 714 (1,949 ratings, 602 fully rated) | 0.981 | 0.976 | 0.554 |

Unseen companies are served as well as known ones because no component uses the company ID. Company IDs follow the legal name, so some
"new" companies are renamed ones. This cannot favour the rule or kNN, but it means the group is not purely new listings.

*Missing ratio test (2025).* Hiding a ratio and estimating its rating with kNN cuts error by 34% for S3 and 36% for S4, but by only 9% for
S2. The engine therefore estimates S3 and S4 and never leverage. This rule was set on 2024 data (threshold: 20%).

## 7. Check against later outcomes

This check does not use the synthetic labels. For non-financial companies scored in 2024:

| 2024 band | Net loss in 2025 (ROA band) | Equity <= 0 in 2025 (leverage band) |
|---|---|---|
| Low | 19% (25 of 134) | 0 of 294 |
| Moderate | 39% (77 of 199) | 0 of 165 |
| High | 72% (165 of 229) | 5 of 101 |

The bands separate later outcomes in the expected order (loss AUC 0.75). Part of this is loss persistence, and only five
negative-equity events exist, so this supports the *risk ordering* and says nothing about *strategy effectiveness*.

## 8. Four concepts that must not be mixed

| Concept | Question it answers | Scale | Basis | It is not |
|---|---|---|---|---|
| Financial vulnerability | How weak is this ratio compared with peers? | 0-100, bands | Percentile in the 2020-2023 reference | a default probability |
| Suitability rating | How strongly does a strategy address that weakness? | 1-5 | 0.5 + V / 20 | proof that the strategy works |
| Priority score | What should be looked at first? | 0-110, High / Medium / Low | V, at most 10 points of adjustments, caps | a forecast of benefit |
| Bankruptcy probability | How likely is failure? | none | **Not estimated.** No verified default labels exist | available anywhere in the output |

The API returns `bankruptcy_probability.value = null` with the reason, so an interface cannot show a score under that name by mistake.

## 9. Verified revenue and corrected data

All 29 non-financial profiles with a footnote number were compared with the original KAP filing. In every case the filing's assets, equity
and liabilities equal the workbook exactly.

| Result | Profiles | Action |
|---|---|---|
| Revenue found: Arena 2023-24, Tiryaki 2023-25 | 5 | Revenue and net income corrected |
| Turnover of securities trading: Osmanlı 2023-24, Ünlü 2023-25, Vakıf MKYO 2023-25 | 8 | Revenue corrected, margin flagged as structurally thin |
| The filing itself shows no current-year revenue | 16 | Margin stays missing |
| Banks, finance companies, insurers | 247 | Not individually checked. These statements have no revenue line comparable with sales, so margin stays missing |

Originals stay in `*_original` columns; `revenue_source` and `net_income_source` name the origin of each used value. Filing lines are
in `data/external/kap_verified_filings.csv` with a link per row. Five corrected rows belong to the 2023 reference, so v2 percentiles moved
by less than one point, and four recommendations changed level because of the reference (Kristal Kola S3, Türker Proje S4) or their own
corrected margin (Ünlü S3, Vakıf MKYO S3). Tiryaki 2025 is now fully assessed.

## 10. Sector peers and trends (context, not score)

- *Source (v4).* KAP's own sector table (kap.org.tr/tr/Sektorler) replaces the public directory used in v3. `sector_source` says how each company was classified:

| `sector_source` | Meaning | Companies | FY2025 non-financial |
|---|---|---|---|
| `kap_official` | KAP's sector table, company listed there | 602 | 560 |
| `kap_official_via_member_id` | Former or respelled name, linked to a listed company by KAP member ID | 44 | 5 |
| `kap_business_description` | Not in the sector table; line of business stated on the company's KAP page | 34 | 33 |
| `statement_type` | Bank, insurer or finance company, known from the statement format | 65 | 0 |
| `company_name_rule` | Lease-certificate (sukuk) vehicles, named as such | 26 | 0 |
| `inferred_from_company_name` | **Guess from the name**; shown as such by the API | 25 | 3 |
| `unknown` | No evidence; compared with all companies | 5 | 2 |

- *Renamed companies* keep their KAP member ID. The page of an old filing links to the member's current record, which connects 138 dataset entities
  into 66 companies with two or more legal names (`data/external/company_links.csv`). The current sector is used for a former name only when it agrees with that name, because some companies
  changed business with their name (Metemtur tourism became Blume Metal). Links are context: `other_names` and an optional combined history. **They do not feed
  the trend points of the ranking**, so the ranking stays identical to v3.
- *Time.* KAP publishes today's sector. For older years it is the best available label, not a historical record.
- *Groups.* KAP detail sectors, merged only where too small. Comparison uses the same sector and the same year, excludes the company, and falls back
  to all non-financial companies below 8 peers.
- *New ratios (v4).* Current and quick ratio, operating margin, borrowings / assets, collection and inventory days, cash cycle, and operating cash flow / assets are compared in the
  same way. Only companies with collected lines count as peers, so check `n_peers`.
- *Why it does not enter the score.* Sector sizes in the 2023 reference are small (many below 30), and the original labels are not
  sector-based, so the gain could not be tested. Sector and general readings agree closely (`outputs/20_sector_vs_general_reading.csv`).
- *Trend* is the change of the vulnerability score within one accounting regime; 15 points is the threshold.

## 11. Statement lines and liquidity

Lines come from the filings named by the KAP notification IDs in the workbook. Collection, checks and coverage are in `docs/DATA_V4.md`. They feed liquidity, peers and
sub-strategies. **They do not enter the score, the ranking or the model comparison**, because 2020-2023 lines are not available for training.

Liquidity needs current assets: current, quick and cash ratio, and operating cash flow / short-term liabilities. The level is a *vulnerability*
level: High means weak liquidity (current ratio below 1.0; Moderate below 1.5). These cut-offs are conventional, not calibrated.

## 12. Sub-strategies

A second layer below the three rated strategies. `relevance = min(parent priority, 100) x share of observable signals met`.
Recommended >= 50, Consider >= 25, Conditional when a feasibility condition fails, Data needed when inputs are missing, Not applicable when sector accounting differs.

| Sub-strategy | Signals | Needs collected lines? |
|---|---|---|
| S2.1 Debt maturity restructuring | short-term share above peer median; current ratio < 1 | No, sharper with them |
| S2.2 Refinancing | borrowings >= 30% of liabilities; operating profit / interest < 1.5 (finance expense is used, and named, when interest is not reported) | Yes |
| S2.3 Capital structure optimization | D/E above, equity ratio below, peer median; needs a profit | No |
| S2.4 Equity strengthening | equity <= 0 or < 1% of assets; or High leverage, weak equity ratio and a loss | No |
| S3.1 Operating cost optimization | net margin below peers while turnover is not; operating loss; operating margin below peers | No, sharper with them |
| S3.2 Revenue growth | turnover below peer median, or down 10% | No |
| S3.3 Financing cost reduction | operating profit / finance expense < 1.5; loss despite operating profit | Yes |
| S4.1 Working capital optimization | trade capital >= 20% of assets; negative operating cash flow; cash cycle longer than last year; above peers | Yes |
| S4.2 Receivables management | receivables >= 20% of assets; collection longer than last year; above peers | Yes |
| S4.3 Inventory management | inventory >= 20% of assets; holding longer than last year; above peers | Yes |
| S4.4 Asset utilization | turnover below peer median and in the weakest third | No |

- Year-on-year days use the two columns of the *same* filing, which share one purchasing power and one classification.
- Brokerage houses and investment trusts get no S4.1-S4.3 advice: their receivables and payables are client and settlement balances.
- Holdings with a finance arm: only commercial receivables, payables and cost of sales are used; `mixed_finance_sector` marks them in the data.
- The gap amounts are arithmetic: closing them may be impossible or undesirable. Material cut-offs (20%, 30%, 1.5) are expert judgement. **There are no labels for
  this layer, so its accuracy has not been measured and none is claimed.**

## 13. What-if simulation: assumptions

Nine levers change the statements while assets = liabilities + equity holds, then the same engine re-scores them. Every response repeats these assumptions
(`standing_assumptions`), shows what the user changed, and lists the money flows (`cash_effects`).

| Topic | Assumption | User can change |
|---|---|---|
| Interest | **Finance expense is not interest**: it also holds exchange losses, bank charges and discounts. Repayment saves nothing unless a rate is stated, and then only on the part that repays borrowings, for a full year. The IAS 29 monetary gain that disappears with the debt is ignored | `interest_rate` |
| Tax | 25% on extra profit once the result is positive. No loss carry-forward, incentive or minimum tax. Extra costs and losses bring no relief | `tax_rate` |
| Debt repayment | Book value, no early-repayment charge. Borrowings first (short, then long), then other liabilities; without borrowing data, short-term liabilities first | amounts |
| Asset sale | Non-current assets at book value; all proceeds repay liabilities; lost income is not deducted. A gain is taxed, a loss is not relieved | `asset_sale_gain_pct` |
| Equity injection | Paid in cash without issue cost; repays liabilities; is not income | `keep_as_cash` |
| Cash | Extra after-tax profit is collected in the year, retained and held as cash; working capital does not grow with sales | `incremental_margin` |

The 25% rate is the standard rate (PwC Tax Summaries, reviewed 9 September 2026). Banks and other financial institutions pay 30%, but simulation excludes them. A 12.5% rate for
pure manufacturers and farmers starts in 2027 and a 10% domestic minimum tax exists; set `tax_rate` when they apply. In v3, repayment order was "short-term items first" and
no lever mentioned interest; D/E, margin and ROA of v3 scenarios are unchanged, and only the short/long split can differ when borrowings are known.

## 14. Multi-objective trade-off search

Minimise (1) composite vulnerability, (2) capital effort = (new equity + 0.5 x assets sold) / assets, (3) net margin improvement needed. A grid of
at most 224 plans is enumerated completely, so the Pareto front is exact for the grid. New equity is limited to 40% of
liabilities, asset sales to 10% of assets, and margin improvement to the sector's upper quartile (at most 10 points). The *balanced plan* is the
efficient plan closest to the ideal point after scaling. No interest saving or tax rate is applied: the margin improvement is an after-tax target.
`repayment_exceeds_borrowings` marks plans that would also have to repay suppliers. Reaching a lower level describes the scoring geometry; it does not say that a plan
is realistic. The weight 0.5 and equal scaling are preferences.

## 15. Limitations

- Labels derive from the same ratios as the inputs. No data show that following a recommendation improves a company.
- Statement lines cover all non-financial companies in FY2025 and FY2024. Earlier years stay unknown until the collector is run for them.
- Reported interest exists for 396 of 603 of the FY2025 companies with lines. Others show finance expense only.
- Interest / year-end borrowings is a rough rate, because borrowings change during the year and IAS 29 restates flows and balances differently.
- Days on year-end balances are sensitive to season and to large orders near the year-end.
- Negative equity is always High. This is conservative: Luo et al. (2021) find that many such (US) firms are healthy, so review each case.
- Total liabilities are not financial debt. "Liabilities to repay" may include payables and advances.
- Sector groups are broad: an IT distributor such as Arena is compared with software companies, which overstates its feasible margin.
- Bank D/E has a small reference (28 profiles) and bank and insurer margins are unavailable.
- The reference is frozen at FY2023 for a clean test. In production it should be refreshed yearly.
- Some workbook rows mix TL and thousand TL (for example C0240 in 2024). Ratios are unaffected; absolute amounts may be.

## References

- Luo, H., Liu, I. and Tripathy, N. (2021). A Study on Firms with Negative Book Value of Equity. *International Review of Finance* 21(1), 145-182.
- McSherry, F. and Najork, M. (2008). Computing Information Retrieval Performance Measures Efficiently in the Presence of Tied Scores. *ECIR 2008*.
- OECD and JRC (2008). *Handbook on Constructing Composite Indicators: Methodology and User Guide*.
- Rendle, S. (2010). Factorization Machines. *IEEE ICDM 2010*.
- Schein, A., Popescul, A., Ungar, L. and Pennock, D. (2002). Methods and Metrics for Cold-Start Recommendations. *SIGIR 2002*.
- Soliman, M. (2008). The Use of DuPont Analysis by Market Participants. *The Accounting Review* 83(3), 823-853.
- IFRS Foundation. *Jurisdiction profile: Türkiye* (IAS 29 application and deferral for financial institutions and insurers).
- Akbank T.A.Ş. Unconsolidated financial statements at 31 December 2023, KAP notification 1246216.
- Arena Bilgisayar 2023 and 2024 filings: KAP notifications 1248965 and 1392338. All 29 filings are linked in `data/external/kap_verified_filings.csv`.
- KAP sector table: kap.org.tr/tr/Sektorler, KAP member pages and filings (accessed 22 December 2026).
- Sector directory used in v3: marketvisuals.net, "BIST Şirketleri Rehberi" (accessed 22 December 2026).
- Koren, Y., Bell, R. and Volinsky, C. (2009). Matrix Factorization Techniques for Recommender Systems. *Computer* 42(8), 30-37.
- Perozzi, B., Al-Rfou, R. and Skiena, S. (2014). DeepWalk: Online Learning of Social Representations. *KDD 2014*.
- PwC Worldwide Tax Summaries. *Türkiye: Taxes on corporate income* (reviewed 9 September 2026).
