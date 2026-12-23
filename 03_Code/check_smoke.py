"""Compare a smoke run with the recorded runs: deterministic models must give the recorded FY2025 value exactly."""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXACT = ["MostPopular", "ItemKNN", "EASE^R", "HW3 NMF", "HW3 SVD", "Company history", "Random walk with restart", "P3alpha", "RP3beta"]


def values(path):
    with open(path, encoding="utf-8", newline="") as f:
        return {r["model"]: float(r["test_ndcg"]) for r in csv.DictReader(f) if r["status"] == "executed" and r["test_ndcg"]}


if __name__ == "__main__":
    new, old = (values(p / "05_Run_Registry" / "run_registry.csv") for p in (Path(sys.argv[1]), ROOT))
    bad = [m for m in EXACT if m not in new or abs(new[m] - old[m]) > 1e-4]
    for m in EXACT:
        print(f"{m:<26} recorded {old.get(m, float('nan')):.4f}  smoke {new.get(m, float('nan')):.4f}")
    files = ["06_Submission/submission.csv", "04_Results/EXP05_constraint_curve.csv", "04_Results/EXP03E_flag_removal.csv"]
    bad += [f for f in files if not (Path(sys.argv[1]) / f).exists()]
    sys.exit(f"SMOKE TEST FAILED: {bad}" if bad else print("SMOKE TEST PASSED"))
