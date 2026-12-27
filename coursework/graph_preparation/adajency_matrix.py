import pandas as pd
from scipy.sparse import load_npz

A = load_npz("02_train_graph/adjacency_weighted.npz")
nodes = pd.read_csv("02_train_graph/nodes.csv")

matrix = pd.DataFrame(
    A.toarray(),
    index=nodes["node_id"],
    columns=nodes["node_id"]
)

print(matrix)

matrix.to_csv("adjacency_weighted_full.csv")