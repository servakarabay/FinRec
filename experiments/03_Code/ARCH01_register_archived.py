"""ARCH01 - Add earlier FinRec results to the registry as archived. They get no Run ID: none was recorded."""
import pandas as pd

from common import PREVIOUS, SPLIT, append_row, dataset_version

# Coursework models whose predictions were saved, with the file that produced them.
SAVED = {"HW4 FM (saved)": "HW5 MF_FM/02_Factorization_Machines.ipynb", "HW MF (saved)": "HW5 MF_FM/01_Standard_Matrix_Factorization.ipynb",
         "Bayesian MF (saved)": "HW5 Bay_Jac_NN/bayesian_mf.py", "GMF (saved)": "HW5 Bay_Jac_NN/FinRec_NCF_Adapted.ipynb",
         "NeuMF hybrid (saved)": "HW5 Bay_Jac_NN/FinRec_NCF_Adapted.ipynb"}


def main():
    base = {"status": "archived", "dataset_version": dataset_version()}
    d = pd.read_csv(PREVIOUS / "16_all_models_common_protocol.csv", encoding="utf-8-sig")
    for r in d[(d.split == "test") & d.model.isin(SAVED)].to_dict("records"):
        append_row(base | {"experiment_id": "ARCH01", "model": r["model"], "source_file": SAVED[r["model"]], "split": SPLIT,
                           "scenario": r["scenario"], "k": 3, "test_ndcg": round(r["NDCG@3"], 6), "test_recall_at_1": round(r["Recall@1"], 6),
                           "other_metrics": f'{{"test_MAE": {r["MAE"]:.6f}, "test_top1_accuracy": {r["Top1_accuracy"]:.6f}}}',
                           "output_path": "FinRec_Engine_v4: outputs/16_all_models_common_protocol.csv",
                           "notes": "Saved coursework predictions, scored in FinRec V4; model not re-run"})
    d = pd.read_csv(PREVIOUS / "14_hw3_original_protocol_reproduction.csv", encoding="utf-8-sig")
    for r in d.to_dict("records"):
        append_row(base | {"experiment_id": "ARCH01", "model": r["model"], "source_file": "HW3 FinRec_Surprise.ipynb",
                           "split": "random 80/20 (not temporal, not comparable)", "seed": 42,
                           "other_metrics": f'{{"test_RMSE": {r["RMSE"]:.6f}, "test_MAE": {r["MAE"]:.6f}}}',
                           "output_path": "FinRec_Engine_v4: outputs/14_hw3_original_protocol_reproduction.csv",
                           "notes": "HW3 random split; future years can enter training"})
    table = PREVIOUS / "RecSys_Project_Table.xlsx"
    if table.exists():
        d = pd.read_excel(table, sheet_name="Results")
        for r in d[(d["Project ID"] == 1) & (d.K == 3)].to_dict("records"):
            append_row(base | {"experiment_id": "ARCH01", "model": r["Model"], "source_file": "not available",
                               "split": "toolkit temporal split, 345 test companies (different protocol, not comparable)",
                               "seed": r["Seeds"], "parameters": r["Best hyperparameters"], "k": 3, "test_ndcg": round(r["NDCG@K"], 6),
                               "test_ndcg_ci95_low": round(r["NDCG CI low"], 6), "test_ndcg_ci95_high": round(r["NDCG CI high"], 6),
                               "test_mrr": round(r["MRR@K"], 6), "output_path": "RecSys Project Table updated(1).xlsx: Results",
                               "notes": "Copied from the project table; code not available, not re-run"})
    for e, title in (("EXP01", "Two-stage"), ("EXP05", "Business rule"), ("EXP06", "Submission"), ("EXP03", "Flag removal")):
        src = {"EXP01": "EXP01_two_stage.py", "EXP05": "EXP05_business_rule.py", "EXP06": "EXP06_submission.py", "EXP03": "EXP03_graph_models.py"}[e]
        append_row({"experiment_id": e, "status": "pending", "model": title, "source_file": src, "notes": "Not implemented; no run and no result"})


if __name__ == "__main__":
    main()
