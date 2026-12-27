# Data access

The repository holds code, documents and aggregate results. It does not hold the company figures.

**Why.** The figures come from filings on the Public Disclosure Platform (KAP, kap.org.tr). KAP's copyright notice does not allow copying, storing or redistributing its
content without written permission from MKK. The worked examples and API samples in this repository show figures of a few companies, so keep the repository private.

**How to get the data.** The instructor receives `FinRec_Data_Package.zip` with the submission. It is for course evaluation only.

> Link or place of the package: **[TO BE FILLED BY THE TEAM]**

**Install.** `python setup_data.py path/to/FinRec_Data_Package.zip`. The script checks every file against `docs/DATA_MANIFEST.sha256` before it writes anything.

## Content of the package

| Path | Content |
|---|---|
| `app/engine/data/raw/` | Ratings with the temporal split, and the statement workbook |
| `app/engine/data/external/` | Statement lines, sectors and renamed companies from KAP, with a source per row |
| `app/engine/data/processed/` | Company-year profiles, original and corrected values side by side |
| `app/engine/artifacts/` | Frozen 2020-2023 reference and engine settings |
| `app/engine/outputs/`, `app/webapp/data/` | Engine results per company |
| `coursework/` | Input files of the homework notebooks and scripts |

## Data preparation

- 276 company-years had a footnote number in the revenue cell. We corrected 13 from the filings. The other 263 have no usable margin.
- 496 of the 10,296 ratings rest on an invalid ratio. They stay in the raw file and are excluded from training and testing in the final experiments.
- Original values are never overwritten. Missing values stay missing.

Details: `app/engine/docs/AUDIT.md`, `app/engine/docs/DATA_V4.md` and `experiments/docs/DATA_CARD.md`.

## Collect the lines again

`app/engine/tools/collect_kap_line_items.py` reads the filings one at a time, about 70 minutes per year. Check KAP's terms first.
