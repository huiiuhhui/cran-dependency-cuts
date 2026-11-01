"""可阻拦性：对目标包 T 的依赖者 X，计算 X 到 T 互不共用连接的路径数 λ(X,T)（门格尔定理：= 隔开 X 与 T 最少要切断的连接数）。
λ=1 表示一个关卡就能挡住 T 的问题传到 X。每个目标随机抽 300 个依赖者（不足则全取），种子 20261101。"""
import json, random, statistics
import networkx as nx
from networkx.algorithms.connectivity import local_edge_connectivity, build_auxiliary_edge_connectivity
from networkx.algorithms.flow import build_residual_network
from cutlib import load, Net
nodes, me = load('cran_required_edges.csv'); N = Net(nodes, me); n = len(nodes)
G = nx.DiGraph(); G.add_nodes_from(N.names)
G.add_edges_from((N.names[u], N.names[v]) for u in range(n) for v in N.out[u])
greedy = json.load(open('results.json', encoding='utf-8'))['main']['greedy']
cov = {}
for d in N.desc:
    while d:
        low = d & -d; i = low.bit_length() - 1; cov[i] = cov.get(i, 0) + 1; d ^= low
hubs = [N.names[i] for i, _ in sorted(cov.items(), key=lambda x: -x[1])[:10]]
rnd = random.Random(20261101)
def measure(T, pool):
    H = G.subgraph(nx.ancestors(G, T) | {T})
    aux = build_auxiliary_edge_connectivity(H); R = build_residual_network(aux, 'capacity')
    xs = sorted(pool); xs = rnd.sample(xs, 300) if len(xs) > 300 else xs
    lam = [local_edge_connectivity(H, x, T, auxiliary=aux, residual=R) for x in xs]
    return {'sampled': len(xs), 'share_lambda1': round(sum(l == 1 for l in lam) / len(lam), 3),
            'median': statistics.median(lam), 'p90': sorted(lam)[int(.9 * (len(lam) - 1))], 'max': max(lam)}
out = {'hubs': [], 'bridges': []}
for T in hubs:
    j = N.idx[T]; best = max(N.loss({(i, j)}) for i in N.inn[j])
    r = measure(T, nx.ancestors(G, T)); r.update(target=T, coverage=cov[j], in_degree=len(N.inn[j]), best_single_in_edge_loss=best)
    out['hubs'].append(r); print(r, flush=True)
for e in greedy:
    u, v = e['edge'].split('->')
    r = measure(v, nx.ancestors(G, u) | {u}); r.update(edge=e['edge'], dependents_behind=len(nx.ancestors(G, u)) + 1)
    out['bridges'].append(r); print(r, flush=True)
json.dump(out, open('mincut.json', 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
