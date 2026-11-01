"""切边试算的公共函数：位集可达、单边/多边删除的增量重算。
A->B 表示 A 依赖 B；desc[x] 为 x 能到达的包（不含自身）的位集。"""
import csv, heapq
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

def load(name):
    edges = [(r['source'], r['target']) for r in csv.DictReader(open(BASE / name, encoding='utf-8'))]
    nodes = [r[next(iter(r))] for r in csv.DictReader(open(BASE / 'nodes.csv', encoding='utf-8'))]
    return nodes, edges

class Net:
    def __init__(self, nodes, edges):
        self.names = list(nodes)
        self.idx = {n: i for i, n in enumerate(self.names)}
        n = len(self.names)
        self.out = [set() for _ in range(n)]
        self.inn = [set() for _ in range(n)]
        for a, b in edges:
            i, j = self.idx[a], self.idx[b]
            self.out[i].add(j); self.inn[j].add(i)
        # 拓扑序：被依赖者在前（出度为零者先算）
        indeg = [len(o) for o in self.out]
        order = [i for i in range(n) if indeg[i] == 0]
        k = 0
        while k < len(order):
            j = order[k]; k += 1
            for p in self.inn[j]:
                indeg[p] -= 1
                if indeg[p] == 0: order.append(p)
        assert len(order) == n, '存在循环'
        self.pos = [0] * n
        for t, i in enumerate(order): self.pos[i] = t
        self.desc = [0] * n
        for i in order:
            d = 0
            for j in self.out[i]: d |= (1 << j) | self.desc[j]
            self.desc[i] = d
        self.pairs = sum(d.bit_count() for d in self.desc)

    def _recompute(self, removed, mask=-1):
        """removed: 要删的边集合。返回 (减少的可达对数, {节点: 新位集})，不修改状态。
        mask: 只统计终点在 mask 内的可达对（用于排除已保护的包）。"""
        out_of = {}
        for u, v in removed: out_of.setdefault(u, set()).add(v)
        new = {}
        heap = [(self.pos[u], u) for u in out_of]
        heapq.heapify(heap); seen = set(out_of)
        loss = 0
        while heap:
            _, x = heapq.heappop(heap)
            gone = out_of.get(x, ())
            d = 0
            for j in self.out[x]:
                if j in gone: continue
                d |= (1 << j) | new.get(j, self.desc[j])
            if d != self.desc[x]:
                new[x] = d
                loss += (self.desc[x] & mask).bit_count() - (d & mask).bit_count()
                for p in self.inn[x]:
                    if p not in seen:
                        seen.add(p); heapq.heappush(heap, (self.pos[p], p))
        return loss, new

    def loss(self, removed, mask=-1):
        return self._recompute(removed, mask)[0]

    def apply(self, removed, mask=-1):
        loss, new = self._recompute(removed, mask)
        for u, v in removed:
            self.out[u].discard(v); self.inn[v].discard(u)
        for x, d in new.items(): self.desc[x] = d
        self.pairs -= loss
        return loss

    def edge(self, a, b): return (self.idx[a], self.idx[b])
    def ename(self, e): return f'{self.names[e[0]]}->{self.names[e[1]]}'
