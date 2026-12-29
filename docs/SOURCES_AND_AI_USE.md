## AI Tools

| AI Tool | Use |
|---|---|
|Claude|Most of the coding phases, graph-based system, web application|
|ChatGPT|Data preparation, syntax checks|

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
