"""Run every completed file in dependency order:  python run_all.py
Pending files (EXP01, EXP05, EXP06) are not part of the active pipeline.
Existing registry rows are kept; new executions get new Run IDs."""
import subprocess
import sys
from pathlib import Path

ORDER = ["DATA01_preprocessing", "DATA02_temporal_split", "BASE01_mostpopular", "BASE02_recentpopular", "BASE03_itemknn",
         "BASE04_easer", "BASE05_matrix_factorization", "MAIN01_rule_engine", "EXP02_ablations", "EXP03_graph_models",
         "EXP04_forensics", "EXP07_tuning", "EVAL02_statistical_tests", "EVAL01_ranking_metrics", "EVAL03_sample_check", "EXP03A_graph_statistics", "EXP03B_p3alpha_rp3beta",
         "EXP03C_lightgcn", "EXP03D_comparison"]

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    for name in ORDER:
        subprocess.run([sys.executable, str(root / f"{name}.py")], check=True)
    # Then, once: python ARCH01_register_archived.py
