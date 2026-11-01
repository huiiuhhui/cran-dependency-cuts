import json
from cutlib import load, Net
nodes, me = load('cran_required_edges.csv')
N = Net(nodes, me)
d = json.load(open('results.json', encoding='utf-8'))
cov = lambda t: sum(1 for x in N.desc if x >> N.idx[t] & 1)
for t in ['rlang', 'cli', 'vctrs', 'lifecycle', 'glue', 'scales', 'pbkrtest']:
    j = N.idx[t]; ls = [N.loss({(i, j)}) for i in N.inn[j]]
    print(t, '直接依赖者', len(ls), '覆盖', cov(t), '单边最大损失', max(ls), '单边损失为0的比例', round(sum(1 for x in ls if x == 0)/len(ls), 3))
# 贪心与排名的重叠
g = [e['edge'] for e in d['main']['greedy']]; s = [e['edge'] for e in d['main']['single_rank']]
print('重合', len(set(g) & set(s)), '仅排名:', sorted(set(s) - set(g)), '仅贪心:', sorted(set(g) - set(s)))
