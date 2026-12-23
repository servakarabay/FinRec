"""DATA01 - Clean company-year profiles and original 1-5 labels (FinRec V4 preprocessing, reused)."""
from common import PROCESSED, save_csv, start_run
from finrec import data_preprocessing as D
from finrec.financial_scoring import score_v1

PROFILES = PROCESSED / "company_year_profiles.csv"
LABELS = PROCESSED / "labels.csv"


def main():
    with start_run("DATA01", __file__, "V4 preprocessing") as run:
        p = D.build_profiles()
        labels = D.original_labels(p)
        raw = D.load_company_scores()
        v1 = score_v1(raw)
        mismatches = int(sum(((v1[s] != raw[s]) & raw[s].notna()).sum() for s in ("S2", "S3", "S4")))
        PROCESSED.mkdir(parents=True, exist_ok=True)
        p.to_csv(PROFILES, index=False)
        labels.to_csv(LABELS, index=False)
        rated = p[p.in_original_ratings]
        run["other_metrics"] = {
            "ratings": len(labels), "rated_company_years": len(rated), "companies": rated.company_id.nunique(),
            "items": labels.strategy_id.nunique(), "duplicate_pairs": int(labels.duplicated(["user_id", "strategy_id"]).sum()),
            "label_reproduction_mismatches": mismatches, "labels_from_invalid_ratio": int(labels.label_invalid.sum())}
        run["output_path"] = save_csv(D.data_quality_summary(p, labels), "DATA01_data_quality_summary.csv")


if __name__ == "__main__":
    main()
