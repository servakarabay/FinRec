# Earlier homework

Kept as handed in. The only edits are Turkish comments and one error message in three HW5 scripts, translated to English.

| Folder | Models | Split |
|---|---|---|
| `HW3_surprise/` | KNN cosine, KNN Pearson, SVD, NMF | Random 80/20 on company-years |
| `HW4_mf_fm/` | Matrix factorization, factorization machine | Temporal: 2020-2023, 2024, 2025 |
| `HW5_similarity_bmf_ncf/` | Similarity, Jaccard, Bayesian MF, MLP, GMF, NeuMF, scoring audit, check of four concordat companies | Temporal |
| `graph_preparation/` | Nodes, edges and matrices; no model | Training years only |

HW3 errors are **not comparable** with the others: the random split mixes years. The models were re-run on one common split in `app/engine/outputs/16_all_models_common_protocol.csv`.

Run each script from its own folder, after `setup_data.py`. Packages: pandas, numpy, scikit-learn, matplotlib, torch; HW3 also needs scikit-surprise and openpyxl.

## Reproduction check, 27 December 2026

Test year 2025, all 2,124 ratings. Reported and re-run values are equal to four decimals.

| Model | File | MAE | RMSE |
|---|---|---|---|
| Bayesian MF | `bayesian_mf.py` | 1.0680 | 1.3224 |
| GMF | `FinRec_NCF_Adapted.ipynb` | 1.0835 | 1.3574 |
| NeuMF | `FinRec_NCF_Adapted.ipynb` | 0.9670 | 1.1938 |
| MLP | `neural_network.py` | 0.9881 | 1.2005 |

NeuMF put S2 first for 680 of 696 companies and tied on the other 16, as reported. The engine tables show NeuMF at MAE 0.956 because they leave out ratings from invalid ratios.
HW4 was not re-run on this date; its notebooks keep their outputs. HW3 was re-run on 22 December (`app/engine/outputs/14_hw3_original_protocol_reproduction.csv`).

`app/engine/docs/AUDIT.md` and `CHECKLIST.md` say that the code of Bayesian MF, GMF and NeuMF was not available. That was true on 22 December; it is here now.
`kap_distress_validation.py` is a case check. No concordat or bankruptcy label was used in training.
