"""Shared paths, run registry and helpers for every ID-based file.

Experiment ID (e.g. BASE03) = the experiment and its source file.
Run ID (e.g. R007)          = one real execution, written by start_run() below."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import resource
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
PREVIOUS = ROOT / "data" / "previous_results"
OUT = Path(os.environ.get("FINREC_OUT", ROOT.parent)).resolve()      # make_smoke.sh writes to its own folder
SMOKE = os.environ.get("FINREC_SMOKE") == "1"                        # fewer seeds and settings; never quoted in the report
RESULTS = OUT / "04_Results"
PREDICTIONS = RESULTS / "predictions"
REGISTRY = OUT / "05_Run_Registry" / "run_registry.csv"
TRACKING = OUT / "05_Run_Registry" / "mlflow.db"
RATINGS_FILE = RAW / "FinRec_HW4_FM_Model_Data_with_Split.csv"

SEED = 42
S = ["S2", "S3", "S4"]
SPLIT = "global temporal: train FY2020-2023, validation FY2024, test FY2025"
FIELDS = ["experiment_id", "run_id", "status", "model", "source_file", "dataset_version", "split", "seed",
          "parameters", "scenario", "k", "val_ndcg", "test_ndcg", "test_ndcg_ci95_low", "test_ndcg_ci95_high",
          "test_recall_at_1", "test_mrr", "other_metrics", "output_path", "started_utc", "seconds", "notes"]


def dataset_version() -> str:
    return "FinRec-HW4 sha256:" + hashlib.sha256(RATINGS_FILE.read_bytes()).hexdigest()[:12]


def read_registry() -> list[dict]:
    if not REGISTRY.exists():
        return []
    with open(REGISTRY, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def append_row(row: dict):
    unknown = set(row) - set(FIELDS)
    if unknown:
        raise KeyError(unknown)
    new = not REGISTRY.exists()
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    with open(REGISTRY, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in FIELDS})


def next_run_id() -> str:
    used = [int(r["run_id"][1:]) for r in read_registry() if r["run_id"].startswith("R")]
    return f"R{max(used, default=0) + 1:03d}"


def _mlflow():
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
    import logging
    logging.getLogger("alembic").setLevel(logging.ERROR)
    import mlflow
    TRACKING.parent.mkdir(parents=True, exist_ok=True)
    mlflow.set_tracking_uri(f"sqlite:///{TRACKING}")
    if mlflow.get_experiment_by_name("FinRec") is None:
        mlflow.create_experiment("FinRec", artifact_location="mlflow-artifacts-not-used")
    mlflow.set_experiment("FinRec")
    return mlflow


def log_mlflow(row: dict, extra_tags=None):
    """Copy one registry row to MLflow. The run name is the Run ID, so R042 is found by its name."""
    mlflow = _mlflow()
    load = lambda k: json.loads(row[k]) if isinstance(row.get(k), str) and row[k].startswith("{") else row.get(k) or {}
    with mlflow.start_run(run_name=row["run_id"]):
        mlflow.set_tags({k: str(row.get(k, "")) for k in ("experiment_id", "run_id", "status", "model", "source_file", "dataset_version",
                                                          "split", "scenario", "output_path", "notes", "started_utc")} | (extra_tags or {}))
        mlflow.log_params({k: str(v)[:480] for k, v in {"seed": row.get("seed", ""), **load("parameters")}.items()})
        m = {k: row.get(k) for k in ("val_ndcg", "test_ndcg", "test_ndcg_ci95_low", "test_ndcg_ci95_high", "test_recall_at_1", "test_mrr", "seconds")}
        for k, v in {**m, **load("other_metrics")}.items():
            try:
                v = float(v)
            except (TypeError, ValueError):
                continue
            if v == v:
                mlflow.log_metric(re.sub(r"[^\w\-. /]", "_", k), v)


@contextmanager
def start_run(experiment_id, source, model, params=None, seed="", scenario="", notes=""):
    """Register one execution. A failed run is registered as failed and the error is raised."""
    run = {"experiment_id": experiment_id, "run_id": next_run_id(), "status": "executed", "model": model,
           "source_file": Path(source).name, "dataset_version": dataset_version(), "split": SPLIT, "seed": seed,
           "parameters": params or {}, "scenario": scenario, "notes": notes,
           "started_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    t = time.time()
    try:
        yield run
    except BaseException as e:
        run["status"], run["notes"] = "failed", f"{type(e).__name__}: {e}"
        raise
    finally:
        run["seconds"] = round(time.time() - t, 2)
        for k in ("parameters", "other_metrics"):
            if isinstance(run.get(k), dict):
                run[k] = json.dumps(run[k], default=float)
        append_row(run)
        log_mlflow(run, {"peak_memory_mb": str(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024)})
        print(f"{run['experiment_id']} / {run['run_id']} {run['status']}: {model} "
              f"val={run.get('val_ndcg', '')} test={run.get('test_ndcg', '')} ({run['seconds']}s)")


def save_csv(df: pd.DataFrame, name: str) -> str:
    """Save to 04_Results and return the path relative to the package root."""
    path = RESULTS / name
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, float_format="%.6g")
    return path.relative_to(OUT).as_posix()


def save_predictions(s, P, name) -> str:
    """Scores for validation and test profiles. NaN means no score without the fallback."""
    m = s.val | s.test
    df = pd.DataFrame(P[m], columns=S)
    df.insert(0, "split", np.where(s.test[m], "test", "validation"))
    df.insert(0, "user_id", s.p.user_id.to_numpy()[m])
    return save_csv(df, f"predictions/{name}.csv")


def load_predictions(s, name) -> np.ndarray:
    d = pd.read_csv(PREDICTIONS / f"{name}.csv").set_index("user_id")[S]
    return d.reindex(s.p.user_id).to_numpy(float)


def pending(experiment_id, source, title, requires, plan):
    """A planned experiment: registers no run, writes no result and exits with code 2."""
    print(f"{experiment_id} PENDING: {title}\n  Source: {Path(source).name}\n  Requires:")
    for x in requires:
        print("   -", x)
    print("  Planned steps:")
    for x in plan:
        print("   -", x)
    print("  No algorithm is implemented here yet and no result exists.")
    sys.exit(2)
