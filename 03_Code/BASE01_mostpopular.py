"""BASE01 - MostPopular: strategies ordered by the number of ratings >= 4 in FY2020-2023."""
import numpy as np

from common import save_predictions, start_run
from DATA02_temporal_split import load_setup, training_matrix
from EVAL01_ranking_metrics import SCENARIO, score_run


def popularity(s, years):
    counts = training_matrix(s, "count", years)[1].sum(0)
    return np.tile(counts, (len(s.X), 1)), counts


def main(experiment="BASE01", source=__file__, model="MostPopular", years=(2020, 2021, 2022, 2023)):
    s = load_setup()
    with start_run(experiment, source, model, {"years": years, "positive": "rating >= 4"}, scenario=SCENARIO["B"]) as run:
        P, counts = popularity(s, years)
        run["other_metrics"] = dict(zip(("count_S2", "count_S3", "count_S4"), counts))
        score_run(run, s, P)
        run["output_path"] = save_predictions(s, P, f"{experiment}_{model.lower()}")


if __name__ == "__main__":
    main()
