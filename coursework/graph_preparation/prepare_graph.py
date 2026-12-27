"""Build leakage-safe FinRec graph artifacts from the original HW4 CSV."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse

STRATEGIES = {"S2": "Reduce Debt", "S3": "Improve Profitability",
              "S4": "Improve Asset Efficiency"}
SAMPLE = ["C0020_2020", "C0003_2020", "C0008_2020"]
KEY = ["user_id", "strategy_id"]
FEATURES = ["company_id", "user_id", "fiscal_year", "statement_type",
            "debt_to_equity", "net_profit_margin", "roa",
            "missing_financial_feature_count", "has_missing_financial_feature",
            "recommended_split"]

def build_graph(rows, profiles, out, sample=False):
    out.mkdir(parents=True, exist_ok=True)
    # Include isolated profiles so the binary graph does not silently lose them.
    users = profiles.user_id.tolist()
    ids = users + list(STRATEGIES)
    assert len(ids) == len(set(ids))
    lookup = {key: i for i, key in enumerate(ids)}
    nodes = profiles.rename(columns={"user_id": "node_id"}).copy()
    nodes["node_type"] = "company_year"
    nodes["strategy_name"] = ""
    item_nodes = pd.DataFrame([{"node_id": k, "node_type": "strategy",
                               "strategy_name": v} for k, v in STRATEGIES.items()])
    nodes = pd.concat([nodes, item_nodes], ignore_index=True)
    nodes.insert(0, "node_index", nodes.node_id.map(lookup))
    nodes = nodes[["node_index", "node_id", "node_type", "strategy_name"] +
                  [c for c in FEATURES if c != "user_id"]]
    nodes.to_csv(out / "nodes.csv", index=False)
    edges = rows[["user_id", "strategy_id", "target_rating"]].rename(
        columns={"user_id": "source", "strategy_id": "target", "target_rating": "rating"})
    edges["source_index"] = edges.source.map(lookup)
    edges["target_index"] = edges.target.map(lookup)
    edges["edge_type"] = "strategy_suitability"
    edges["is_high_suitability"] = edges.rating.ge(4)
    edges["weight"] = edges.rating
    edges.to_csv(out / "edges_weighted.csv", index=False)
    binary = edges[edges.is_high_suitability].copy()
    binary["weight"] = 1
    binary.to_csv(out / "edges_binary.csv", index=False)
    r = rows.pivot(index="user_id", columns="strategy_id", values="target_rating").reindex(
        index=users, columns=list(STRATEGIES))
    r.to_csv(out / "interaction_matrix.csv")
    # Keep absent observations missing, separately from observed low scores.
    r.ge(4).astype("Int64").where(r.notna()).to_csv(out / "interaction_matrix_binary.csv")
    r.notna().astype(int).to_csv(out / "observed_rating_mask.csv")
    result = {"profile_count": len(users), "strategy_count": 3, "node_count": len(ids),
              "known_ratings": len(edges), "missing_ratings": int(r.isna().sum().sum())}
    for kind, e in [("weighted", edges), ("binary", binary)]:
        src, dst = e.source_index.to_numpy(), e.target_index.to_numpy()
        weights = e.weight.to_numpy(dtype=np.float64)
        adjacency = sparse.csr_matrix((np.r_[weights, weights],
                    (np.r_[src, dst], np.r_[dst, src])), shape=(len(ids), len(ids)))
        assert (adjacency != adjacency.T).nnz == 0 and np.all(adjacency.diagonal() == 0)
        assert adjacency.nnz == 2 * len(e)
        degree = np.asarray((adjacency != 0).sum(axis=1)).ravel()
        strength = np.asarray(adjacency.sum(axis=1)).ravel()
        inv = np.divide(1., strength, out=np.zeros_like(strength), where=strength != 0)
        transition = (sparse.diags(inv) @ adjacency).tocsr()
        assert np.allclose(np.asarray(transition.sum(axis=1)).ravel(), (strength > 0).astype(float))
        sparse.save_npz(out / f"adjacency_{kind}.npz", adjacency)
        sparse.save_npz(out / f"transition_{kind}.npz", transition)
        pd.DataFrame({"node_index": range(len(ids)), "node_id": ids,
                      "degree": degree, "strength": strength}).to_csv(out / f"degree_{kind}.csv", index=False)
        if sample:
            pd.DataFrame(adjacency.toarray().astype(int), index=ids, columns=ids).to_csv(
                out / f"adjacency_{kind}.csv")
            pd.DataFrame(transition.toarray(), index=ids, columns=ids).to_csv(
                out / f"transition_{kind}.csv")
        result[kind] = {"edges": len(e), "adjacency_shape": list(adjacency.shape),
                        "bipartite_density": len(e)/(len(users)*3),
                        "isolated_profiles": int((degree[:len(users)] == 0).sum()),
                        "nonzero_entries": int(adjacency.nnz)}
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    d = pd.read_csv(args.input)
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    assert not d.duplicated(KEY).any()
    assert d.target_rating.between(1, 5).all()
    assert set(d.strategy_id) == set(STRATEGIES)
    assert d.groupby("user_id")[FEATURES].nunique(dropna=False).max().max() == 1
    split_year = {2020:"train",2021:"train",2022:"train",2023:"train",2024:"validation",2025:"test"}
    assert (d.fiscal_year.map(split_year) == d.recommended_split).all()
    profiles = d[FEATURES].drop_duplicates("user_id").sort_values("user_id")
    train = d[d.recommended_split.eq("train")].copy()
    train_profiles = profiles[profiles.recommended_split.eq("train")].copy()
    assert set(train.user_id) == set(train_profiles.user_id)
    sample = train[train.user_id.isin(SAMPLE)].copy()
    sample_profiles = train_profiles.set_index("user_id").loc[SAMPLE].reset_index()
    assert len(sample) == 9
    sample.to_csv(out / "sample_source_rows.csv", index=False)
    summary = {"source_rows": len(d), "companies": d.company_id.nunique(),
               "company_year_profiles": len(profiles), "strategy_count": 3,
               "full_rating_density": len(d)/(len(profiles)*3),
               "full_high_rating_count": int(d.target_rating.ge(4).sum()),
               "binary_threshold": 4, "train_years": [2020,2021,2022,2023],
               "sample_graph": build_graph(sample, sample_profiles, out / "01_sample", True),
               "train_graph": build_graph(train, train_profiles, out / "02_train_graph")}
    ev = out / "03_evaluation"
    ev.mkdir(exist_ok=True)
    for split in ["validation","test"]:
        split_rows = d[d.recommended_split.eq(split)]
        p = profiles[profiles.recommended_split.eq(split)].copy()
        p["company_seen_in_train"] = p.company_id.isin(train_profiles.company_id)
        p.to_csv(ev / f"{split}_profiles.csv", index=False)
        split_rows[["user_id","company_id","fiscal_year","strategy_id","target_rating"]].to_csv(
            ev / f"{split}_targets.csv", index=False)
        assert not set(p.user_id) & set(train_profiles.user_id)
        summary[split] = {"profiles": len(p), "ratings": len(split_rows),
                          "profiles_with_company_seen_in_train": int(p.company_seen_in_train.sum()),
                          "profiles_with_new_company": int((~p.company_seen_in_train).sum())}
    (out / "graph_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
