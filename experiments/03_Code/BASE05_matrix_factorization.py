"""BASE05 - Matrix factorization from the coursework (HW3 SVD and NMF, scikit-surprise)
on the common temporal split. The code is finrec.benchmarks from FinRec V4, reused as is."""
from common import SEED, save_predictions, start_run
from DATA02_temporal_split import load_setup, with_fallback
from EVAL01_ranking_metrics import SCENARIO, score_run
from finrec import benchmarks as B

PARAMS = {"HW3 SVD": {"n_factors": 20, "n_epochs": 20}, "HW3 NMF": {"n_factors": 20, "n_epochs": 50}}


def main():
    s = load_setup()
    for name, params in PARAMS.items():
        with start_run("BASE05", __file__, name, params, seed=SEED, scenario=SCENARIO["B"]) as run:
            P = with_fallback(s, B.hw3_on_common_protocol(s)[name])
            score_run(run, s, P, is_rating=True)
            run["output_path"] = save_predictions(s, P, "BASE05_" + name.split()[1].lower())


if __name__ == "__main__":
    main()
