"""EXP01 - Two-stage retriever and ranker (200 to 10). STATUS: PENDING, not implemented."""
from common import pending

if __name__ == "__main__":
    pending("EXP01", __file__, "Two-stage retriever and ranker",
            ["issued course dataset (at least 200 eligible items; FinRec has 3)", "BASE03 or BASE04 as retriever"],
            ["retrieve 200 items per user", "rank them to 10", "report Recall@200 and cost for three seeds"])
