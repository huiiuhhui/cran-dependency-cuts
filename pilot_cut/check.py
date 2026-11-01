import random, time, networkx as nx
from cutlib import load, Net
nodes, edges = load('cran_required_edges.csv')
t=time.time(); N = Net(nodes, edges); print('build', round(time.time()-t,2),'s pairs', N.pairs)
assert N.pairs == 697982
c = N.idx['cpp11']; print('cpp11 cov', sum(1 for d in N.desc if d>>c & 1))
e1, e2 = N.edge('isoband','cpp11'), N.edge('tidyr','cpp11')
# 用 networkx 重算核对随机边组合
G = nx.DiGraph(); G.add_nodes_from(range(len(nodes)))
for u in range(len(nodes)):
    for v in N.out[u]: G.add_edge(u, v)
def nx_pairs(H): return sum(len(nx.descendants(H, x)) for x in H)
allE = list(G.edges()); random.seed(1)
for trial in range(3):
    S = random.sample(allE, 5) + [e1, e2][:trial]
    H = G.copy(); H.remove_edges_from(S)
    assert 697982 - nx_pairs(H) == N.loss(set(S)), trial
print('nx 核对通过')
t=time.time(); n=0
sample = random.sample(allE, 3000)
for e in sample: N.loss({e}); n+=1
print('3000 单边评估', round(time.time()-t,2),'s')
