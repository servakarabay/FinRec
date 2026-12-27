# Sources and AI use

## AI tools

| Period | Tool | Used for |
|---|---|---|
| Until 21 December 2026 (HW3, HW4, HW5, status report, graph preparation) | **[TO BE FILLED BY THE TEAM: tools used, or none]** | **[TO BE FILLED]** |
| From 22 December 2026 | Claude (Anthropic) | Most of the code in `app/` and `experiments/`: data corrections, engine v2 to v4, web application, baselines, two-stage and graph experiments. Also first drafts of the graph report, slides, one-page summary and the documents in this repository |

The team set the goals and requirements. Claude wrote and ran the code listed above. Commits by Claude show it as author and carry a `Co-Authored-By` line.

## Course material we built on

| Source | What we added |
|---|---|
| `NCF_Lab.ipynb`, a lab notebook on neural collaborative filtering with MovieLens | `FinRec_NCF_Adapted.ipynb`: explicit 1-5 ratings instead of clicks, no negative sampling, financial ratios as inputs, temporal split |
| Homework instructions and graph lecture slides | Adapted to three strategies; see `experiments/docs/REQUIREMENTS_AUDIT.md` |

No pretrained recommendation model was used.

## Data

| Source | Use |
|---|---|
| KAP, Public Disclosure Platform, kap.org.tr | Annual statements 2020-2025, statement lines, sector table |
| marketvisuals.net, "BIST Şirketleri Rehberi" | Sector labels in engine v3 only; replaced by KAP's table in v4 |
| News reports, linked per company in `docs/concordat_cases.csv` | Dates of the 8 concordat cases |

## Methods

| Method | Reference |
|---|---|
| Matrix factorization | Koren, Bell and Volinsky (2009), *Computer* 42(8) |
| Factorization machines | Rendle (2010), IEEE ICDM |
| GMF, NeuMF | He et al. (2017), WWW |
| DeepWalk | Perozzi, Al-Rfou and Skiena (2014), KDD |
| P3alpha | Cooper et al. (2014), WWW Companion |
| RP3beta | Paudel et al. (2016), ACM TiiS 7(1) |
| LightGCN | He et al. (2020), SIGIR |
| Tied scores in ranking metrics | McSherry and Najork (2008), ECIR |
| Cold start | Schein et al. (2002), SIGIR |
| Simple against neural baselines | Ferrari Dacrema et al. (2019), RecSys; Rendle et al. (2020), RecSys |
| Composite indicators | OECD and JRC (2008), *Handbook on Constructing Composite Indicators* |
| DuPont analysis | Soliman (2008), *The Accounting Review* 83(3) |

More financial and legal references: `app/engine/docs/METHODOLOGY.md`.

## Software

numpy, pandas, SciPy, scikit-learn, scikit-surprise, PyTorch, gensim, NetworkX, MLflow, matplotlib, FastAPI, uvicorn, React, TypeScript, Vite, ECharts, Lucide icons and the Inter typeface.
