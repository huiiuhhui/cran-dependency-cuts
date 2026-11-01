"""切边试算：选 K 条依赖连接断开，比较逐步选择、单边排名、随机三种方法缩小的可达包对。"""
import json, random, sys, time
from cutlib import load, Net
K = 20; R = 100; SEED = 20261101
out = {'K': K, 'random_trials': R, 'seed': SEED}
nodes, me = load('cran_required_edges.csv'); _, se = load('cran_load_namespace_edges.csv')

def run(edges, tag):
    N = Net(nodes, edges); base = N.pairs
    allE = [(u, v) for u in range(len(nodes)) for v in N.out[u]]
    t = time.time()
    single = {e: N.loss({e}) for e in allE}
    print(tag, 'single done', round(time.time()-t), 's', flush=True)
    top = sorted(allE, key=lambda e: -single[e])[:K]
    top_curve, acc = [], set()
    for e in top:
        acc.add(e); top_curve.append(N.loss(acc))
    greedy, gcurve = [], []
    G = Net(nodes, edges)
    for k in range(K):
        cand = [(u, v) for u in range(len(nodes)) for v in G.out[u]]
        best = max(cand, key=lambda e: G.loss({e}))
        G.apply({best}); greedy.append(best); gcurve.append(base - G.pairs)
        print(tag, 'greedy', k+1, N.ename(best), base - G.pairs, flush=True)
    rnd = random.Random(SEED)
    rand = sorted(N.loss(set(rnd.sample(allE, K))) for _ in range(R))
    zero = sum(1 for e in allE if single[e] == 0)
    return N, base, single, top, top_curve, greedy, gcurve, rand, zero

res = {}
for tag, edges in (('main', me), ('side', se)):
    N, base, single, top, tc, gr, gc, rand, zero = run(edges, tag)
    res[tag] = dict(N=N, base=base, top=top, gr=gr)
    out[tag] = {'reachable_pairs': base, 'edges': len(single), 'edges_zero_single_effect': zero,
        'single_rank': [{'edge': N.ename(e), 'single_loss': single[e]} for e in top],
        'single_rank_cum': tc,
        'greedy': [{'edge': N.ename(e), 'cum_loss': c} for e, c in zip(gr, gc)],
        'random_cum_K': {'min': rand[0], 'median': rand[R//2], 'max': rand[-1]}}
# 交叉：一张图上选出的连接放到另一张图里
for a, b in (('main', 'side'), ('side', 'main')):
    Na, Nb = res[a]['N'], res[b]['N']
    for meth in ('gr', 'top'):
        es = {Nb.edge(*Na.ename(e).split('->')) for e in res[a][meth] if Na.names[e[1]] in Nb.idx}
        es = {e for e in es if e[1] in Nb.out[e[0]]}
        out[f'{a}_{meth}_in_{b}'] = {'edges_present': len(es), 'loss': Nb.loss(es)}
json.dump(out, open('results.json', 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in out.items() if not isinstance(v, dict) or 'loss' in v}, ensure_ascii=False))
