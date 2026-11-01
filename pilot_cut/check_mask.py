# 核对：带保护集合时，单边损失 = networkx 重算差值
import random, networkx as nx
from cutlib import load, Net
nodes, me = load('cran_required_edges.csv'); N = Net(nodes, me); n = len(nodes)
prot = [N.idx[x] for x in ('rlang', 'cli', 'scales')]
mask = (1 << n) - 1
for i in prot: mask &= ~(1 << i)
G = nx.DiGraph(); G.add_nodes_from(range(n)); G.add_edges_from((u, v) for u in range(n) for v in N.out[u])
def exp(H): return sum(len(nx.descendants(H, x) - set(prot)) for x in H)
b = exp(G); random.seed(2)
cands = [N.edge('ggplot2', 'scales'), N.edge('ggplot2', 'rlang')] + random.sample(list(G.edges()), 3)
for e in cands:
    H = G.copy(); H.remove_edge(*e); assert b - exp(H) == N.loss({e}, mask), N.ename(e)
print('mask 核对通过')
