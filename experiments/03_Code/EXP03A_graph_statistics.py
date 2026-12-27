"""EXP03A - Statistics of the training graph: components, k-cores and communities.

Companies and strategies are nodes. An edge means at least one training year with rating >= 4."""
import networkx as nx
import numpy as np
import pandas as pd

from graph_common import common, load_setup, positives

SEEDS = (1, 2, 3)


def build(ids, R):
    G = nx.Graph()
    G.add_nodes_from(ids)
    G.add_nodes_from(common.S)
    G.add_weighted_edges_from((ids[i], common.S[j], float(R[i, j])) for i, j in zip(*np.nonzero(R)))
    return G


def main():
    s = load_setup()
    ids, R = positives(s)
    G = build(ids, R)
    with common.start_run("EXP03A", __file__, "Training graph statistics", {"edge": "rating >= 4 in FY2020-2023", "louvain_weight": "years"},
                          seed="1,2,3") as run:
        parts = sorted((len(c) for c in nx.connected_components(G)), reverse=True)
        core = pd.Series(nx.core_number(G))
        rows = [("nodes: companies", len(ids)), ("nodes: strategies", R.shape[1]), ("edges", G.number_of_edges()),
                ("bipartite density", G.number_of_edges() / R.size), ("connected components", len(parts)),
                ("largest component, nodes", parts[0]), ("isolated companies", sum(1 for x in ids if G.degree(x) == 0))]
        rows += [(f"companies with {k} strategies", int(((R > 0).sum(1) == k).sum())) for k in range(4)]
        rows += [(f"companies linked to {j}", int((R[:, i] > 0).sum())) for i, j in enumerate(common.S)]
        rows += [(f"nodes in the {k}-core", int((core >= k).sum())) for k in range(1, int(core.max()) + 1)]
        rows += [("nodes in the 4-core", int((core >= 4).sum()))]
        big = G.subgraph(max(nx.connected_components(G), key=len))
        comm = []
        for q in SEEDS:
            c = nx.community.louvain_communities(big, weight="weight", seed=q)
            Q = nx.community.modularity(big, c, weight="weight")
            for k, x in enumerate(sorted(c, key=len, reverse=True), 1):
                comm.append({"seed": q, "modularity": Q, "community": k, "companies": len(x - set(common.S)),
                             "strategies": " ".join(sorted(x & set(common.S)))})
        comm = pd.DataFrame(comm)
        per = comm.groupby("seed").agg(n=("community", "size"), Q=("modularity", "first"))
        rows += [("Louvain communities, mean of 3 seeds", per.n.mean()), ("Louvain modularity, mean of 3 seeds", per.Q.mean())]
        common.save_csv(comm, "EXP03A_communities.csv")
        run["other_metrics"] = {k: round(float(v), 4) for k, v in rows}
        run["output_path"] = common.save_csv(pd.DataFrame(rows, columns=["statistic", "value"]), "EXP03A_graph_statistics.csv")


if __name__ == "__main__":
    main()
