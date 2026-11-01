"""混合逐步选择：每步在"保护一个包（它自己不出错）"与"在一条连接上设卡"之间选单位代价收益最大者。
暴露面 = 可达有序包对 (a,b) 中 b 未被保护的数目。保护 b 只去掉以 b 为源头的问题，b 的依赖出的问题仍可经 b 传播。
用法：python mixed.py 节点代价 预算"""
import json, sys, time
from cutlib import load, Net
cost_node, budget = int(sys.argv[1]), int(sys.argv[2])
nodes, me = load('cran_required_edges.csv')
N = Net(nodes, me); n = len(nodes); base = N.pairs
mask = (1 << n) - 1
def coverage_counts():
    cnt = [0] * n
    for d in N.desc:
        while d:
            low = d & -d; cnt[low.bit_length() - 1] += 1; d ^= low
    return cnt
steps, spent, exposure = [], 0, base
while True:
    t = time.time()
    cnt = coverage_counts()
    best_node = max((i for i in range(n) if mask >> i & 1), key=lambda i: cnt[i])
    node_gain = cnt[best_node]
    best_edge, edge_gain = None, -1
    for u in range(n):
        for v in N.out[u]:
            g = N.loss({(u, v)}, mask)
            if g > edge_gain: best_edge, edge_gain = (u, v), g
    opts = []
    if spent + 1 <= budget: opts.append((edge_gain / 1, 'edge'))
    if spent + cost_node <= budget: opts.append((node_gain / cost_node, 'node'))
    if not opts: break
    kind = max(opts)[1]
    if kind == 'edge':
        g = N.apply({best_edge}, mask); spent += 1; name = N.ename(best_edge)
    else:
        g = node_gain; mask &= ~(1 << best_node); spent += cost_node; name = N.names[best_node]
    exposure -= g
    assert exposure == sum((d & mask).bit_count() for d in N.desc)
    steps.append({'kind': kind, 'what': name, 'gain': g, 'spent': spent, 'cum_pct': round(100 * (base - exposure) / base, 2)})
    print(steps[-1], round(time.time() - t), 's', flush=True)
json.dump({'node_cost': cost_node, 'budget': budget, 'base': base, 'steps': steps},
          open(f'mixed_{cost_node}.json', 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
