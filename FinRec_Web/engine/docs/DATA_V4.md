# Statement Line Items: Source, Checks and Coverage

## Source and method

The uploaded workbooks hold totals only (assets, equity, short- and long-term liabilities, revenue, net income). KAP's official item-query export offers the
same totals and nothing more. The detailed lines were therefore read from the individual filings, by the notification IDs in the merged workbook.

- *Files:* `data/external/kap_line_items.csv` (TL; one row per company-year), written by `tools/collect_kap_line_items.py`.
- *Pace:* one request at a time. KAP limited the first, faster run (HTTP 429); the script stopped and continued more slowly. It waits when asked to and gives up after a third refusal.
- *FY2024:* taken from the prior-year column of the FY2025 filing for 461 companies, and from the company's own FY2024 filing for the other 117. IAS 29 restates the prior-year column to 2025 purchasing power, so it is divided by the common factor between
  it and the FY2024 filing (median 1.3089). A row is accepted only when total assets, equity, both liability totals and revenue show the same factor within 0.5%.

## Checks

| Check | Result |
|---|---|
| Hand-read values (29 filings) | 253 of 261 equal. The other 8 are short-term borrowings where the hand-read value had left out the current portion of long-term borrowings; the collected value is right |
| FY2025 filings against workbook totals | total assets 603/603; equity 603/603; short term liabilities 603/603; long term liabilities 603/603; net income 603/603 |
| Previous year taken from comparatives | 541 of 675 filings accepted. 10 company-years also have their own filing: 97.8% of 223 items agree within 1% |
| Unit | TL 1087, thousand TL 170, million TL 4 rows; no foreign presentation currency |
| Consolidation | Every row agrees with the workbook label |
| Borrowings within their liability section, parts within current assets | Holds in every usable row |
| Ranking after adding the data | 0 of 8,580 values differ from v3 |

| Topic | Treatment |
|---|---|
| Unit | The filing states TL, 1.000 TL or 1.000.000 TL. Everything is stored in TL and used in thousand TL |
| Currency | Only TL presentation is used. No foreign presentation currency occurred |
| Consolidation | The filing's label is compared with the workbook |
| Period | Period-end is stored. Special fiscal years are kept as filed (Tiryaki Agro closes on 30 June) |
| Blank cells | Missing, never zero. An item becomes zero only when the filing says 0, or when the presented lines already add up to the section total (`zero_by_identity`) |
| Expense signs | Filed as negatives, stored as positives. A positive entry is accepted only if an identity in the same statement confirms it; otherwise it stays missing |
| Errors in the filing | Some filers left last year's figure in the current column (Pasifik Holding 2025 cost of sales, for example). A value identical in both columns, or borrowings above their section total, becomes missing and is flagged (54 values in 35 rows) |
| Short-term borrowings | Current borrowings **plus** the current portion of long-term borrowings. Both must be known. Eight of the 29 hand-read v3 values had left out the second part |
| Interest | The interest add-back in the cash flow statement. Finance expense is stored separately |
| Finance arms | Commercial lines only; finance-sector receivables, payables and costs are not mixed in |

## Coverage, non-financial companies

| Statement line | FY2025 before | FY2025 after | FY2024 before | FY2024 after |
|---|---|---|---|---|
| Current assets | 11 (1.8%) | 603 (100.0%) | 8 (1.4%) | 578 (100.0%) |
| Cash | 11 (1.8%) | 603 (100.0%) | 8 (1.4%) | 578 (100.0%) |
| Trade receivables | 6 (1.0%) | 599 (99.3%) | 7 (1.2%) | 578 (100.0%) |
| Inventories | 2 (0.3%) | 595 (98.7%) | 2 (0.3%) | 577 (99.8%) |
| Trade payables | 10 (1.7%) | 602 (99.8%) | 8 (1.4%) | 578 (100.0%) |
| Short term borrowings | 4 (0.7%) | 587 (97.3%) | 5 (0.9%) | 572 (99.0%) |
| Long term borrowings | 4 (0.7%) | 591 (98.0%) | 5 (0.9%) | 574 (99.3%) |
| Cost of sales | 3 (0.5%) | 581 (96.4%) | 5 (0.9%) | 560 (96.9%) |
| Gross profit | 4 (0.7%) | 603 (100.0%) | 5 (0.9%) | 576 (99.7%) |
| Operating profit | 11 (1.8%) | 603 (100.0%) | 8 (1.4%) | 578 (100.0%) |
| Finance expense | 11 (1.8%) | 595 (98.7%) | 7 (1.2%) | 568 (98.3%) |
| Interest expense | 0 (0.0%) | 396 (65.7%) | 0 (0.0%) | 374 (64.7%) |
| Operating cash flow | 11 (1.8%) | 603 (100.0%) | 8 (1.4%) | 578 (100.0%) |

Totals: 603 companies in FY2025 and 578 in FY2024.


| Sub-strategy or layer (FY2025, 603 companies) | Evaluated before | Evaluated after | Not applicable |
|---|---|---|---|
| S2.1 Debt maturity restructuring | 603 | 603 | 0 |
| S2.2 Refinancing | 4 | 577 | 0 |
| S2.3 Capital structure optimization | 603 | 603 | 0 |
| S2.4 Equity strengthening | 603 | 603 | 0 |
| S3.1 Operating cost optimization | 591 | 595 | 0 |
| S3.2 Revenue growth | 591 | 591 | 0 |
| S3.3 Financing cost reduction | 11 | 595 | 0 |
| S4.1 Working capital optimization | 1 | 553 | 39 |
| S4.2 Receivables management | 3 | 557 | 39 |
| S4.3 Inventory management | 1 | 556 | 39 |
| S4.4 Asset utilization | 591 | 591 | 0 |
| Liquidity (current ratio) | 11 | 603 | 0 |

Full table: `outputs/21_coverage_before_after.csv`. Status changes: `outputs/22_sub_strategy_changes_v3_v4.csv`.

## What is still missing

- *Interest* is not stated separately, or not reliably, by 207 of 603 companies in FY2025. It stays missing and is never replaced by finance expense.
- *FY2020-2023:* only 80 company-years, a by-product of filings read for checks and of comparative columns. Trends in line items therefore cover two years. The ranking keeps its 2020-2025 history.
- *Banks, insurers and finance companies* use other statement formats and were not collected.
- *Purchases* are not reported, so payable days use cost of sales.

## Collecting more years

```bash
python tools/collect_kap_line_items.py fetch --cache kap_cache --years 2023 2021   # each filing also fills the year before it
python tools/collect_kap_line_items.py build --cache kap_cache
python run_company_reports.py && python run_coverage.py
```

About 8 filings a minute: roughly 70 minutes a year. `fetch` resumes where it stopped. Keep the cache folder: `build` rewrites the table from it, so a new cache must
first fetch 2025 again.

## Rights

KAP's copyright notice (kap.org.tr/tr/icerik/Diger/telif-hakki-ve-cekince-ihbari) allows use for information and does not allow copying, storing or redistributing content without the
prior written permission of MKK. The table is limited to the figures this student project needs, with a link per row. **Ask MKK before publishing a web
application that shows these figures to the public**, or show ratios and link to the filing.
