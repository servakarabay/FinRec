# Verification cases

Cases 1-3, 5, 6, 10 and 11 are real KAP companies. Cases marked hypothetical use invented inputs.

## case1_high_leverage

**GÜLERMAK AĞIR SANAYİ İNŞAAT VE TAAHHÜT A.Ş.: Reduce Debt (High).**

- Ratios: D/E 2.665376, NPM 0.094046, ROA 0.065822, asset turnover 0.699888, negative equity False
- Vulnerability: leverage 90.4 (High), profitability 46.1 (Low), asset_return 48.1 (Low), composite 68.7 (Moderate)

| Rank | Strategy | Priority | Score | Suitability | Basis | kNN score | Urgency |
|---|---|---|---|---|---|---|---|
| 1 | S2 Reduce Debt | High | 90.4 | 5.0 | rule_v2 | 4.84 | Near-term review |
| 2 | S4 Improve Asset Efficiency | Low | 48.1 | 2.9 | rule_v2 | 3.38 | Monitor |
| 3 | S3 Improve Profitability | Low | 46.1 | 2.8 | rule_v2 | 2.84 | Monitor |

**S2 Reduce Debt**: Debt-to-Equity is 2.67 against a reference median of 0.62; it is higher (more adverse) than about 90% of 543 non-financial peers. Previous year: 4.07, so the ratio is better this year.
- Gap: Debt-to-Equity of 1.50 is the edge of the Moderate band; at constant equity this equals 20,760,303 less total liabilities.
- Refinancing options review: The company is profitable: compare refinancing terms and the scope for deleveraging from retained earnings.
- Debt maturity review: Short-term items are 55% of total liabilities; map the maturity profile against expected cash inflows.
- Interest-bearing debt check: Interest-bearing debt is 30% of total liabilities; direct the review to payables and other operating liabilities.

**S4 Improve Asset Efficiency**: ROA is 6.6% against a reference median of 6.1%; it is lower (more adverse) than about 48% of 545 non-financial peers. Previous year: 8.6%, so the ratio is worse this year.
- Monitor asset returns: No asset-efficiency action is indicated by ROA; track it annually.

**S3 Improve Profitability**: Net Profit Margin is 9.4% against a reference median of 7.8%; it is lower (more adverse) than about 46% of 534 non-financial peers. Previous year: 10.3%, so the ratio is worse this year.
- Monitor margin: No profitability intervention is indicated by the net margin; track it annually.

Similar training profiles: YAPI KREDİ YATIRIM MENKUL DEĞERLER A.Ş. 2022 (distance 1.29); OTOKAR OTOMOTİV VE SAVUNMA SANAYİ A.Ş. 2022 (distance 2.49); BRİSA BRIDGESTONE SABANCI LASTİK SANAYİ VE TİCARET A.Ş. 2021 (distance 3.59)

Warnings:
- Scores compare with all non-financial companies; read them together with the sector comparison.

## case2_weak_profitability

**ÇAN2 TERMİK A.Ş.: Improve Profitability (High); Improve Asset Efficiency (High).**

- Ratios: D/E 0.075155, NPM -0.162477, ROA -0.032361, asset turnover 0.199172, negative equity False
- Vulnerability: leverage 8.5 (Low), profitability 91.4 (High), asset_return 84.6 (High), composite 48.2 (Moderate)

| Rank | Strategy | Priority | Score | Suitability | Basis | kNN score | Urgency |
|---|---|---|---|---|---|---|---|
| 1 | S3 Improve Profitability | High | 91.4 | 5.0 | rule_v2 | 5.0 | Immediate review |
| 2 | S4 Improve Asset Efficiency | High | 89.6 | 4.73 | rule_v2 | 4.52 | Immediate review |
| 3 | S2 Reduce Debt | Low | 8.5 | 1.0 | rule_v2 | 1.0 | Monitor |

**S3 Improve Profitability**: Net Profit Margin is -16.2% against a reference median of 7.8%; it is lower (more adverse) than about 91% of 534 non-financial peers. The value is negative because the company reported a net loss, which places it in the High band by rule. Previous year: -20.2%, so the ratio is better this year. Net losses were reported in 2 consecutive available years.
- Gap: Net Profit Margin of 0.0% is the edge of the Moderate band; at constant revenue this equals 1,000,876 more net profit.
- Loss decomposition: Separate operating, financing, tax and monetary-position items to locate the source of the loss.
- Persistent-loss turnaround review: Losses in 2 consecutive reported years: review the viability of loss-making lines.
- Revenue base assessment: Asset turnover is also weak: check whether fixed costs are spread over too little revenue.
- Operating cost analysis: Benchmark cost of sales and operating expenses to revenue against peers with a similar profile.

**S4 Improve Asset Efficiency**: ROA is -3.2% against a reference median of 6.1%; it is lower (more adverse) than about 85% of 545 non-financial peers. The value is negative because the company reported a net loss, which places it in the High band by rule. Previous year: -4.8%, so the ratio is better this year. DuPont check: asset turnover is 0.20 (peer median 0.67), so the low return is mainly turnover-driven.
- Gap: ROA of 0.0% is the edge of the Moderate band; at constant total assets this equals 1,000,876 more net profit.
- Asset utilization assessment: Turnover is 0.20 against a peer median of 0.67: check capacity use, receivables and inventory days.
- Low-return asset review: Rank asset groups by return and flag idle or non-core items.
- Capital allocation review: Compare planned investments with the current return on assets before committing capital.

**S2 Reduce Debt**: Debt-to-Equity is 0.08 against a reference median of 0.62; it is higher (more adverse) than about 8% of 543 non-financial peers. Previous year: 0.15, so the ratio is better this year.
- Monitor leverage: No deleveraging action is indicated by D/E; track it annually.

Similar training profiles: ALTINYAĞ MADENCİLİK VE ENERJİ YATIRIMLARI SANAYİ VE TİCARET A.Ş. 2023 (distance 1.65); ÖZDERİCİ GAYRİMENKUL YATIRIM ORTAKLIĞI A.Ş. 2023 (distance 4.49); RTA LABORATUVARLARI BİYOLOJİK ÜRÜNLER İLAÇ VE MAKİNE SANAYİ TİCARET A.Ş. 2023 (distance 4.73)

Warnings:
- Scores compare with all non-financial companies; read them together with the sector comparison.

## case3_low_vulnerability

**HİTİT BİLGİSAYAR HİZMETLERİ A.Ş.: no priority intervention is indicated; continue monitoring.**

- Ratios: D/E 0.243235, NPM 0.235287, ROA 0.105392, asset turnover 0.447928, negative equity False
- Vulnerability: leverage 20.4 (Low), profitability 24.9 (Low), asset_return 31.2 (Low), composite 24.2 (Low)

| Rank | Strategy | Priority | Score | Suitability | Basis | kNN score | Urgency |
|---|---|---|---|---|---|---|---|
| 1 | S4 Improve Asset Efficiency | Low | 31.2 | 2.06 | rule_v2 | 1.59 | Monitor |
| 2 | S3 Improve Profitability | Low | 24.9 | 1.75 | rule_v2 | 1.8 | Monitor |
| 3 | S2 Reduce Debt | Low | 20.4 | 1.52 | rule_v2 | 1.18 | Monitor |

**S4 Improve Asset Efficiency**: ROA is 10.5% against a reference median of 6.1%; it is lower (more adverse) than about 31% of 545 non-financial peers. Previous year: 10.6%, so the ratio is worse this year.
- Monitor asset returns: No asset-efficiency action is indicated by ROA; track it annually.

**S3 Improve Profitability**: Net Profit Margin is 23.5% against a reference median of 7.8%; it is lower (more adverse) than about 25% of 534 non-financial peers. Previous year: 24.7%, so the ratio is worse this year.
- Monitor margin: No profitability intervention is indicated by the net margin; track it annually.

**S2 Reduce Debt**: Debt-to-Equity is 0.24 against a reference median of 0.62; it is higher (more adverse) than about 20% of 543 non-financial peers. Previous year: 0.25, so the ratio is better this year.
- Monitor leverage: No deleveraging action is indicated by D/E; track it annually.

Similar training profiles: KUYAŞ YATIRIM A.Ş. 2023 (distance 1.83); METRO TİCARİ VE MALİ YATIRIMLAR HOLDİNG A.Ş. 2020 (distance 2.34); ARSAN TEKSTİL TİCARET VE SANAYİ A.Ş. 2020 (distance 3.19)

Warnings:
- Scores compare with all non-financial companies; read them together with the sector comparison.

## case4_new_company_hypothetical

**Hypothetical Manufacturing Co. (not a real company): Improve Profitability (High); Reduce Debt (High); Improve Asset Efficiency (High).**

- Ratios: D/E 2.4, NPM -0.05, ROA -0.041176, asset turnover 0.823529, negative equity False
- Vulnerability: leverage 89.0 (High), profitability 85.8 (High), asset_return 86.1 (High), composite 87.4 (High)

| Rank | Strategy | Priority | Score | Suitability | Basis | kNN score | Urgency |
|---|---|---|---|---|---|---|---|
| 1 | S3 Improve Profitability | High | 95.8 | 4.79 | rule_v2 | 4.39 | Immediate review |
| 2 | S2 Reduce Debt | High | 94.0 | 4.95 | rule_v2 | 5.0 | Immediate review |
| 3 | S4 Improve Asset Efficiency | High | 91.1 | 4.8 | rule_v2 | 4.58 | Near-term review |

**S3 Improve Profitability**: Net Profit Margin is -5.0% against a reference median of 7.8%; it is lower (more adverse) than about 86% of 534 non-financial peers. The value is negative because the company reported a net loss, which places it in the High band by rule. Previous year: 1.7%, so the ratio is worse this year.
- Gap: Net Profit Margin of 0.0% is the edge of the Moderate band; at constant revenue this equals 35,000 more net profit.
- Loss decomposition: Separate operating, financing, tax and monetary-position items to locate the source of the loss.
- Operating cost analysis: Benchmark cost of sales and operating expenses to revenue against peers with a similar profile.

**S2 Reduce Debt**: Debt-to-Equity is 2.40 against a reference median of 0.62; it is higher (more adverse) than about 89% of 543 non-financial peers. Previous year: 1.62, so the ratio is worse this year. A net loss in the same year reduces equity and pushes leverage up further.
- Gap: Debt-to-Equity of 1.50 is the edge of the Moderate band; at constant equity this equals 226,069 less total liabilities.
- Financing cost assessment: The company is loss-making and highly levered: isolate finance expenses to test how much of the loss they explain.
- Debt maturity review: Short-term items are 70% of total liabilities; map the maturity profile against expected cash inflows.
- Interest-bearing debt check: Interest-bearing debt is 63% of total liabilities; direct the review to borrowings.

**S4 Improve Asset Efficiency**: ROA is -4.1% against a reference median of 6.1%; it is lower (more adverse) than about 86% of 545 non-financial peers. The value is negative because the company reported a net loss, which places it in the High band by rule. Previous year: 1.6%, so the ratio is worse this year.
- Gap: ROA of 0.0% is the edge of the Moderate band; at constant total assets this equals 35,000 more net profit.
- Low-return asset review: Rank asset groups by return and flag idle or non-core items.
- Capital allocation review: Compare planned investments with the current return on assets before committing capital.

Similar training profiles: MAVİ GİYİM SANAYİ VE TİCARET A.Ş. 2020 (distance 0.54); MMC SANAYİ VE TİCARİ YATIRIMLAR A.Ş. 2021 (distance 0.83); ARMADA BİLGİSAYAR SİSTEMLERİ SANAYİ VE TİCARET A.Ş. 2021 (distance 1.05)

Warnings:
- Scores compare with all non-financial companies; read them together with the sector comparison.

## case5_negative_equity

**BİRLİK MENSUCAT TİCARET VE SANAYİ İŞLETMESİ A.Ş.: Reduce Debt (High); Improve Profitability (High); Improve Asset Efficiency (High).**

- Ratios: D/E None, NPM -0.174221, ROA -0.294469, asset turnover 1.6902, negative equity True
- Vulnerability: leverage 100.0 (High), profitability 91.6 (High), asset_return 97.4 (High), composite 97.3 (High)

| Rank | Strategy | Priority | Score | Suitability | Basis | kNN score | Urgency |
|---|---|---|---|---|---|---|---|
| 1 | S2 Reduce Debt | High | 105.0 | 5.0 | rule_v2 | 5.0 | Immediate review |
| 2 | S3 Improve Profitability | High | 96.6 | 5.0 | rule_v2 | 5.0 | Immediate review |
| 3 | S4 Improve Asset Efficiency | High | 92.4 | 5.0 | rule_v2 | 5.0 | Near-term review |

**S2 Reduce Debt**: Total equity is zero or negative, so D/E is undefined. This is treated as the most adverse leverage state, never as low leverage. A net loss in the same year reduces equity and pushes leverage up further.
- Gap: Equity must rise by 13,285 just to reach zero.
- Equity restoration assessment: Quantify the equity shortfall and obtain a legal assessment of the capital-loss provisions (Turkish Commercial Code, Art. 376).
- Financing cost assessment: The company is loss-making and highly levered: isolate finance expenses to test how much of the loss they explain.
- Debt maturity review: Short-term items are 99% of total liabilities; map the maturity profile against expected cash inflows.
- Interest-bearing debt check: Interest-bearing debt is 2% of total liabilities; direct the review to payables and other operating liabilities.

**S3 Improve Profitability**: Net Profit Margin is -17.4% against a reference median of 7.8%; it is lower (more adverse) than about 92% of 534 non-financial peers. The value is negative because the company reported a net loss, which places it in the High band by rule. Previous year: -11.7%, so the ratio is worse this year. Net losses were reported in 6 consecutive available years.
- Gap: Net Profit Margin of 0.0% is the edge of the Moderate band; at constant revenue this equals 34,884 more net profit.
- Loss decomposition: Separate operating, financing, tax and monetary-position items to locate the source of the loss.
- Persistent-loss turnaround review: Losses in 6 consecutive reported years: review the viability of loss-making lines.
- Revenue and pricing assessment: Assets generate sales at or above the peer median but little is retained: test pricing, product mix and discounts.
- Operating cost analysis: Benchmark cost of sales and operating expenses to revenue against peers with a similar profile.

**S4 Improve Asset Efficiency**: ROA is -29.4% against a reference median of 6.1%; it is lower (more adverse) than about 97% of 545 non-financial peers. The value is negative because the company reported a net loss, which places it in the High band by rule. Previous year: -17.2%, so the ratio is worse this year. DuPont check: asset turnover is 1.69 (peer median 0.67), so the low return is mainly margin-driven.
- Gap: ROA of 0.0% is the edge of the Moderate band; at constant total assets this equals 34,884 more net profit.
- Address margin before assets: Turnover (1.69) is not the weak link (peer median 0.67); low ROA is margin-driven, so treat this together with S3.
- Capital allocation review: Compare planned investments with the current return on assets before committing capital.

Similar training profiles: MARSHALL BOYA VE VERNİK SANAYİİ A.Ş. 2021 (distance 0.75); VİKİNG KAĞIT VE SELÜLOZ A.Ş. 2020 (distance 1.23); CARREFOURSA CARREFOUR SABANCI TİCARET MERKEZİ A.Ş. 2021 (distance 1.48)

Warnings:
- Zero or negative equity: D/E is undefined and leverage vulnerability is set to High by rule.
- Scores compare with all non-financial companies; read them together with the sector comparison.

## case6_missing_information

**YEŞİL YATIRIM HOLDİNG A.Ş.: Improve Asset Efficiency (High); Improve Profitability (Medium).**

- Ratios: D/E 0.003219, NPM None, ROA -0.053291, asset turnover None, negative equity False
- Vulnerability: leverage 0.6 (Low), profitability None (Insufficient information), asset_return 87.3 (High), composite 43.9 (Moderate)

| Rank | Strategy | Priority | Score | Suitability | Basis | kNN score | Urgency |
|---|---|---|---|---|---|---|---|
| 1 | S4 Improve Asset Efficiency | High | 87.3 | 4.87 | rule_v2 | 4.58 | Near-term review |
| 2 | S3 Improve Profitability | Medium | 79.9 | 4.5 | model_estimate | 3.52 | Planned review |
| 3 | S2 Reduce Debt | Low | 0.6 | 1.0 | rule_v2 | 1.0 | Monitor |

**S4 Improve Asset Efficiency**: ROA is -5.3% against a reference median of 6.1%; it is lower (more adverse) than about 87% of 545 non-financial peers. The value is negative because the company reported a net loss, which places it in the High band by rule. Previous year: -15.5%, so the ratio is better this year.
- Gap: ROA of 0.0% is the edge of the Moderate band; at constant total assets this equals 71,624 more net profit.
- Low-return asset review: Rank asset groups by return and flag idle or non-core items.
- Capital allocation review: Compare planned investments with the current return on assets before committing capital.

**S3 Improve Profitability**: Net Profit Margin is not available. The rating is estimated from similar training companies using the remaining ratios, so priority is capped at Medium. Net losses were reported in 4 consecutive available years.
- Provide interpretable revenue data: The margin could not be computed; this rating is estimated from similar companies and must be confirmed.
- Loss decomposition: Separate operating, financing, tax and monetary-position items to locate the source of the loss.
- Persistent-loss turnaround review: Losses in 4 consecutive reported years: review the viability of loss-making lines.
- Operating cost analysis: Benchmark cost of sales and operating expenses to revenue against peers with a similar profile.

**S2 Reduce Debt**: Debt-to-Equity is 0.00 against a reference median of 0.62; it is higher (more adverse) than about 1% of 543 non-financial peers. Previous year: 0.00, so the ratio is worse this year.
- Monitor leverage: No deleveraging action is indicated by D/E; track it annually.

Similar training profiles: İŞ GİRİŞİM SERMAYESİ YATIRIM ORTAKLIĞI A.Ş. 2020 (distance 3.14); MERİT TURİZM YATIRIM VE İŞLETME A.Ş. 2021 (distance 3.8); EURO YATIRIM HOLDİNG A.Ş. 2023 (distance 3.85)

Warnings:
- Source revenue cell holds a footnote number, not an amount; net profit margin was discarded.
- Insufficient information for profitability vulnerability (suitability estimated from similar companies).
- Scores compare with all non-financial companies; read them together with the sector comparison.

## case7_same_company_improved_hypothetical

**Hypothetical Manufacturing Co. (not a real company): Reduce Debt (Medium).**

- Ratios: D/E 0.790698, NPM 0.109756, ROA 0.116883, asset turnover 1.064935, negative equity False
- Vulnerability: leverage 59.9 (Moderate), profitability 42.9 (Low), asset_return 26.1 (Low), composite 47.2 (Low)

| Rank | Strategy | Priority | Score | Suitability | Basis | kNN score | Urgency |
|---|---|---|---|---|---|---|---|
| 1 | S2 Reduce Debt | Medium | 54.9 | 3.49 | rule_v2 | 3.17 | Planned review |
| 2 | S3 Improve Profitability | Low | 42.9 | 2.64 | rule_v2 | 2.37 | Monitor |
| 3 | S4 Improve Asset Efficiency | Low | 26.1 | 1.8 | rule_v2 | 1.56 | Monitor |

**S2 Reduce Debt**: Debt-to-Equity is 0.79 against a reference median of 0.62; it is higher (more adverse) than about 60% of 543 non-financial peers. Previous year: 2.40, so the ratio is better this year.
- Gap: Debt-to-Equity of 0.62 is the edge of the Low band; at constant equity this equals 72,609 less total liabilities.
- Refinancing options review: The company is profitable: compare refinancing terms and the scope for deleveraging from retained earnings.
- Capital structure analysis: Leverage is above the peer median but not extreme: set a target range before adding new liabilities.
- Debt maturity review: Short-term items are 68% of total liabilities; map the maturity profile against expected cash inflows.
- Interest-bearing debt check: Interest-bearing debt is 44% of total liabilities; direct the review to payables and other operating liabilities.

**S3 Improve Profitability**: Net Profit Margin is 11.0% against a reference median of 7.8%; it is lower (more adverse) than about 43% of 534 non-financial peers. Previous year: -5.0%, so the ratio is better this year.
- Monitor margin: No profitability intervention is indicated by the net margin; track it annually.

**S4 Improve Asset Efficiency**: ROA is 11.7% against a reference median of 6.1%; it is lower (more adverse) than about 26% of 545 non-financial peers. Previous year: -4.1%, so the ratio is better this year.
- Monitor asset returns: No asset-efficiency action is indicated by ROA; track it annually.

Similar training profiles: VESTEL BEYAZ EŞYA SANAYİ VE TİCARET A.Ş. 2020 (distance 2.04); AKÇANSA ÇİMENTO SANAYİ VE TİCARET A.Ş. 2022 (distance 3.12); PETKİM PETROKİMYA HOLDİNG A.Ş. 2021 (distance 3.25)

Warnings:
- Scores compare with all non-financial companies; read them together with the sector comparison.

## case8_new_company_ratios_only_hypothetical

**Hypothetical Ratio-Only Co.: Improve Asset Efficiency (Medium); Improve Profitability (Medium); Reduce Debt (Medium).**

- Ratios: D/E 0.9, NPM 0.02, ROA 0.01, asset turnover 0.5, negative equity False
- Vulnerability: leverage 63.9 (Moderate), profitability 69.3 (Moderate), asset_return 73.6 (Moderate), composite 67.7 (Moderate)

| Rank | Strategy | Priority | Score | Suitability | Basis | kNN score | Urgency |
|---|---|---|---|---|---|---|---|
| 1 | S4 Improve Asset Efficiency | Medium | 73.6 | 4.18 | rule_v2 | 4.26 | Planned review |
| 2 | S3 Improve Profitability | Medium | 69.3 | 3.96 | rule_v2 | 4.0 | Planned review |
| 3 | S2 Reduce Debt | Medium | 63.9 | 3.7 | rule_v2 | 4.0 | Planned review |

**S4 Improve Asset Efficiency**: ROA is 1.0% against a reference median of 6.1%; it is lower (more adverse) than about 74% of 545 non-financial peers.
- Gap: ROA of 6.1% is the edge of the Low band.
- Low-return asset review: Rank asset groups by return and flag idle or non-core items.
- Capital allocation review: Compare planned investments with the current return on assets before committing capital.

**S3 Improve Profitability**: Net Profit Margin is 2.0% against a reference median of 7.8%; it is lower (more adverse) than about 69% of 534 non-financial peers.
- Gap: Net Profit Margin of 7.8% is the edge of the Low band.
- Profit margin improvement opportunities: The company is profitable but below the peer median: prioritise the largest margin gaps by segment.
- Operating cost analysis: Benchmark cost of sales and operating expenses to revenue against peers with a similar profile.

**S2 Reduce Debt**: Debt-to-Equity is 0.90 against a reference median of 0.62; it is higher (more adverse) than about 64% of 543 non-financial peers.
- Gap: Debt-to-Equity of 0.62 is the edge of the Low band.
- Refinancing options review: The company is profitable: compare refinancing terms and the scope for deleveraging from retained earnings.
- Capital structure analysis: Leverage is above the peer median but not extreme: set a target range before adding new liabilities.
- Obtain the liability breakdown: Split total liabilities into interest-bearing debt, trade payables and other items, by maturity, before deciding on any deleveraging route.

Similar training profiles: KLİMASAN KLİMA SANAYİ VE TİCARET A.Ş. 2022 (distance 0.93); KOLEKSİYON MOBİLYA SANAYİ A.Ş. 2023 (distance 1.3); BİRLEŞİM MÜHENDİSLİK ISITMA SOĞUTMA HAVALANDIRMA SANAYİ VE TİCARET A.Ş. 2021 (distance 1.47)

Warnings:
- Scores compare with all non-financial companies; read them together with the sector comparison.

## case9_new_company_insufficient_data_hypothetical

**Hypothetical Sparse Co.: no strategy can be ranked with the available information.**

- Ratios: D/E None, NPM None, ROA None, asset turnover None, negative equity False
- Vulnerability: leverage None (Insufficient information), profitability None (Insufficient information), asset_return None (Insufficient information), composite None (Insufficient information)

| Rank | Strategy | Priority | Score | Suitability | Basis | kNN score | Urgency |
|---|---|---|---|---|---|---|---|
| None | S2 Reduce Debt | Not assessed | None | None | not_available | None | Not assessed |
| None | S3 Improve Profitability | Not assessed | None | None | not_available | None | Not assessed |
| None | S4 Improve Asset Efficiency | Not assessed | None | None | not_available | None | Not assessed |

**S2 Reduce Debt**: Debt-to-Equity is not available or not interpretable; no rating is given.

**S3 Improve Profitability**: Net Profit Margin is not available or not interpretable; no rating is given.

**S4 Improve Asset Efficiency**: ROA is not available or not interpretable; no rating is given.

Warnings:
- Insufficient information for leverage vulnerability.
- Insufficient information for profitability vulnerability.
- Insufficient information for asset return vulnerability.
- Composite vulnerability needs leverage and at least one earnings indicator; no category is given.
- Scores compare with all non-financial companies; read them together with the sector comparison.

## case10_bank

**AKBANK T.A.Ş.: Reduce Debt (Medium); Improve Asset Efficiency (Medium).**

- Ratios: D/E 9.755823, NPM None, ROA 0.01716, asset turnover None, negative equity False
- Vulnerability: leverage 71.4 (Moderate), profitability None (Insufficient information), asset_return 59.0 (Moderate), composite 65.2 (Moderate)

| Rank | Strategy | Priority | Score | Suitability | Basis | kNN score | Urgency |
|---|---|---|---|---|---|---|---|
| 1 | S2 Reduce Debt | Medium | 71.4 | 4.07 | rule_v2 | None | Planned review |
| 2 | S4 Improve Asset Efficiency | Medium | 59.0 | 3.45 | rule_v2 | 4.46 | Planned review |
| None | S3 Improve Profitability | Not assessed | None | None | not_available | None | Not assessed |

**S2 Reduce Debt**: Debt-to-Equity is 9.76 against a reference median of 7.09; it is higher (more adverse) than about 71% of 28 bank / asset-management peers. Previous year: 9.47, so the ratio is worse this year. Priority is capped at Medium: funding liabilities are part of the business model of financial institutions.
- Regulatory capital review: Assess leverage with capital-adequacy and funding-mix data; D/E alone is not decision-useful for financial institutions.

**S4 Improve Asset Efficiency**: ROA is 1.7% against a reference median of 2.5%; it is lower (more adverse) than about 59% of 105 bank / asset-management peers. Previous year: 1.7%, so the ratio is better this year.
- Gap: ROA of 2.5% is the edge of the Low band; at constant total assets this equals 26,746,517 more net profit.
- Low-return asset review: Rank asset groups by return and flag idle or non-core items.
- Capital allocation review: Compare planned investments with the current return on assets before committing capital.

**S3 Improve Profitability**: Net Profit Margin is not available or not interpretable; no rating is given.

Similar training profiles: TÜRKİYE İHRACAT KREDİ BANKASI A.Ş. 2023 (distance 9.0); BURGAN BANK A.Ş. 2023 (distance 9.18); TÜRKİYE İŞ BANKASI A.Ş. 2023 (distance 10.51)

Warnings:
- Source revenue cell holds a footnote number, not an amount; net profit margin was discarded.
- D/E was recovered from net income, ROA and equity because source liabilities were footnote numbers.
- Insufficient information for profitability vulnerability.
- Small reference group for debt_to_equity (n=28); the percentile is imprecise.

## case11_history_only_outlook_2026

**GÜLERMAK AĞIR SANAYİ İNŞAAT VE TAAHHÜT A.Ş.: outlook for 2026 from 2025 ratios; replace it when 2026 statements are available.**

- 1. Reduce Debt: forecast 4.54, Medium (provisional)
- 2. Improve Profitability: forecast 3.33, Low (provisional)
- 3. Improve Asset Efficiency: forecast 3.09, Low (provisional)

Warnings:
- Forecast, not an assessment: current-year statements were not available.
- Priority is provisional and never High without current statements.
