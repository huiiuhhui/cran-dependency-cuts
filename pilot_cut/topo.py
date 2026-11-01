"""拓扑指标对照：不做删边模拟，只按结构指标给连接排名取前 K 条，用同一评价（减少的可达包对）与逐步选择比较。
指标：目标包直接依赖者数、目标包全部依赖者数、上下游规模乘积、经过该边的路径数、边介数（抽样近似与精确）。"""
import json, random, time
import networkx as nx
from cutlib import load, Net
K = 20; SEED = 20261101; BETW_K = 1000
nodes, me = load('cran_required_edges.csv')
N = Net(nodes, me); n = len(nodes); base = N.pairs
allE = [(u, v) for u in range(n) for v in N.out[u]]

anc = [0] * n  # 全部依赖者数
for d in N.desc:
    while d:
        low = d & -d; anc[low.bit_length() - 1] += 1; d ^= low
desc = [d.bit_count() for d in N.desc]

# 路径数：pin[x] 为终点是 x 的路径数（含长度 0），pout[x] 为起点是 x 的路径数（含长度 0）
order = sorted(range(n), key=lambda i: N.pos[i])  # 被依赖者在前
pout = [1] * n
for x in order:
    pout[x] = 1 + sum(pout[j] for j in N.out[x])
pin = [1] * n
for x in reversed(order):
    pin[x] = 1 + sum(pin[p] for p in N.inn[x])

t = time.time()
G = nx.DiGraph(); G.add_nodes_from(range(n)); G.add_edges_from(allE)
eb = nx.edge_betweenness_centrality(G, k=BETW_K, normalized=False, seed=SEED)
print('betweenness', round(time.time() - t), 's', flush=True)

scores = {
    'target_direct_dependents': lambda e: len(N.inn[e[1]]),
    'target_all_dependents': lambda e: anc[e[1]],
    'reach_product': lambda e: (1 + anc[e[0]]) * (1 + desc[e[1]]),
    'path_count': lambda e: pin[e[0]] * pout[e[1]],
    'edge_betweenness_sampled': lambda e: eb[e],
}
t = time.time()
ebx = nx.edge_betweenness_centrality(G, normalized=False)  # 精确，全部源点
print('exact betweenness', round(time.time() - t), 's', flush=True)
scores['edge_betweenness_exact'] = lambda e: ebx[e]
greedy = json.load(open('results.json', encoding='utf-8'))['main']['greedy']
gset = {g['edge'] for g in greedy}
out = {'K': K, 'base': base, 'betweenness_sources': BETW_K, 'seed': SEED,
       'greedy_loss': greedy[-1]['cum_loss'], 'methods': {}}
for name, f in scores.items():
    rnd = random.Random(SEED)
    key = {e: (f(e), rnd.random()) for e in allE}  # 同分时随机定序
    top = sorted(allE, key=lambda e: key[e], reverse=True)[:K]
    loss = N.loss(set(top))
    names = [N.ename(e) for e in top]
    out['methods'][name] = {'loss': loss, 'pct': round(100 * loss / base, 2),
        'overlap_with_greedy': len(gset & set(names)), 'edges': names}
    print(name, loss, round(100 * loss / base, 2), '% 与逐步重合', len(gset & set(names)), names[:5], flush=True)
json.dump(out, open('topo.json', 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
