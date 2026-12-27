"""Run the graph homework steps in dependency order:  python run_homework.py [--from-scratch]

Default: the steps added after Week 12. They reuse the recorded Week 12 predictions (R003-R041).
--from-scratch also re-runs the Week 12 baselines and graph models. make_smoke.sh uses it with reduced settings.
Existing registry rows are kept; every execution gets a new Run ID in run_registry.csv and in MLflow."""
import subprocess
import sys
import time
from pathlib import Path

DATA = ["DATA01_preprocessing", "DATA02_temporal_split", "DATA03_expanded_catalog"]
WEEK12 = ["BASE01_mostpopular", "BASE02_recentpopular", "BASE03_itemknn", "BASE04_easer", "BASE05_matrix_factorization", "EXP03_graph_models",
          "EXP03A_graph_statistics", "EXP03B_p3alpha_rp3beta", "EXP03C_lightgcn", "EXP03D_comparison"]
NEW = ["BASE05B_mf_tuning", "BASE06_history", "EXP01_two_stage", "EXP02B_main_model_ablations", "EXP03E_flag_removal", "EXP03F_depth_diagnostics", "FIG01_layer_depth", "EXP05_business_rule",
       "EVAL04_final_comparison", "EXP04B_flags_and_errors", "EXP06_submission", "LOG01_import_week12_runs"]

if __name__ == "__main__":
    root, start = Path(__file__).resolve().parent, time.time()
    for name in DATA + (WEEK12 if "--from-scratch" in sys.argv else []) + NEW:
        t = time.time()
        subprocess.run([sys.executable, "-W", "ignore", str(root / f"{name}.py")], check=True)
        print(f"--- {name}: {time.time() - t:.0f} s", flush=True)
    print(f"finished in {(time.time() - start) / 60:.1f} minutes")
