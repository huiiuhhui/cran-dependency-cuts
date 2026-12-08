"""网络演化：新包挂靠谁 + 优先连接检验。

口径与 pilot_cut/snapshot.py 完全一致：排除 Path 记录、Depends+Imports+LinkingTo、
目标必须在索引内、同包对去重、R 不作节点。

输入为仓库内三份冻结索引：
  pilot_cut/snapshots/2021-11-01/PACKAGES.gz
  pilot_cut/snapshots/2023-11-01/PACKAGES.gz
  PACKAGES.gz（2026-10-26 主快照）

输出：
  evolution/evolution_result.json
  evolution/figures/evolution.png（由 plot_evolution.py 生成）

只做描述性统计 + 置换检验，不做因果断言。

用法（在仓库根目录）：
  python evolution/evolution.py
  python evolution/plot_evolution.py
"""
import gzip
import hashlib
import json
import random
import re
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent

SNAPS = {
    '2021': REPO / 'pilot_cut/snapshots/2021-11-01/PACKAGES.gz',
    '2023': REPO / 'pilot_cut/snapshots/2023-11-01/PACKAGES.gz',
    '2026': REPO / 'PACKAGES.gz',
}

TRIALS = 2000
SEED = 20261130


def parse(path):
    """解析 PACKAGES.gz，返回节点名、边集与指纹。口径同 pilot_cut/snapshot.py。"""
    raw = path.read_bytes()
    text = gzip.decompress(raw).decode('utf-8')
    records, cur, last = [], {}, None
    for line in text.splitlines() + ['']:
        if not line.strip():
            if cur:
                records.append(cur)
            cur, last = {}, None
        elif line[0].isspace():
            cur[last] += ' ' + line.strip()
        else:
            k, _, v = line.partition(':')
            cur[k] = v.strip()
            last = k
    recs = [r for r in records if not r.get('Path')]
    names = [r['Package'] for r in recs]
    assert len(names) == len(set(names)), 'duplicate package names'
    present = set(names)
    pat = re.compile(r'^([A-Za-z][A-Za-z0-9.]*)\s*(?:\(([^()]*)\))?$')
    edges = set()
    bad = 0
    for r in recs:
        for f in ('Depends', 'Imports', 'LinkingTo'):
            for tok in filter(None, (t.strip() for t in r.get(f, '').split(','))):
                m = pat.fullmatch(tok)
                if not m:
                    bad += 1
                    continue
                t = m.group(1)
                if t != 'R' and t in present and t != r['Package']:
                    edges.add((r['Package'], t))
    return {
        'names': names,
        'present': present,
        'edges': edges,
        'records': len(records),
        'path_excluded': len(records) - len(recs),
        'unparsed': bad,
        'sha256': hashlib.sha256(raw).hexdigest(),
        'bytes': len(raw),
    }


def degrees(g):
    """入度 = 被依赖数；出度 = 依赖数。"""
    indeg = Counter()
    outdeg = Counter()
    for s, t in g['edges']:
        outdeg[s] += 1
        indeg[t] += 1
    return indeg, outdeg


def degree_summary(g):
    """单份快照的入度分布摘要。"""
    indeg, _ = degrees(g)
    vals = sorted(indeg[n] for n in g['names'])
    n = len(vals)

    def q(p):
        return vals[min(n - 1, int(p * n))]

    return {
        'nodes': n,
        'edges': len(g['edges']),
        'mean_indeg': round(sum(vals) / n, 3),
        'median_indeg': q(0.5),
        'p90_indeg': q(0.9),
        'p99_indeg': q(0.99),
        'max_indeg': vals[-1],
        'top1pct_share': round(100 * sum(vals[-max(1, n // 100):]) / sum(vals), 2),
        'top10pct_share': round(100 * sum(vals[-max(1, n // 10):]) / sum(vals), 2),
        'isolated_as_target': sum(1 for v in vals if v == 0),
        'indeg_hist': dict(sorted(Counter(vals).items())[:15]),
    }


def evolution(g0, g1, label, seed=SEED):
    """g0 = 早快照，g1 = 晚快照。看 g1 中的新包把依赖挂到谁身上。"""
    old = g0['present']
    names1 = g1['names']
    new = set(names1) - old
    indeg0, _ = degrees(g0)
    base = len(g0['names'])

    # 新包发出、且目标在早快照已存在的边
    targets = [(t) for s, t in g1['edges'] if s in new and t in old]
    cnt = Counter(targets)
    n_edges = len(targets)

    # 观察值：挂靠目标在早快照的入度均值
    degs = [indeg0[t] for t in targets]
    obs_mean = round(statistics.mean(degs), 3) if degs else 0

    # 基线 A：在全部老包里均匀随机抽目标
    uniform_mean = round(statistics.mean(indeg0[n] for n in g0['names']), 3)

    # 基线 B：按入度加权抽（纯优先连接的理论期望），sum(d^2)/sum(d)
    total_d = sum(indeg0.values())
    pa_mean = round(sum(d * d for d in indeg0.values()) / total_d, 3)

    # 头部集中度：新包挂靠目标里，落在早快照入度前 10% 的比例。
    # 排序键固定为（入度降序, 包名升序），避免同度包在边界处因集合迭代顺序不同而漂移。
    k = max(1, base // 10)
    ranked = sorted(g0['names'], key=lambda n: (-indeg0[n], n))
    top = set(ranked[:k])
    hit = sum(1 for t in targets if t in top)
    hit_rate = round(100 * hit / n_edges, 2) if n_edges else 0

    # 置换检验：在老包里均匀抽同样多的目标，看命中 top10% 的比例。
    # 每次抽样命中数服从 Binomial(n_edges, k/base)，直接抽样与逐次抽取等价，但快两个数量级。
    rnd = random.Random(seed)
    p_hit = k / base

    def one_trial(rng):
        if hasattr(rng, 'binomialvariate'):
            hits = rng.binomialvariate(n_edges, p_hit)
        else:  # Python < 3.12 兼容：逐次伯努利抽样
            hits = sum(1 for _ in range(n_edges) if rng.random() < p_hit)
        return 100 * hits / n_edges

    null_rates = [one_trial(rnd) for _ in range(TRIALS)]
    null_mean = round(statistics.mean(null_rates), 2)
    null_sd = round(statistics.stdev(null_rates), 3)
    p = round((1 + sum(1 for r in null_rates if r >= hit_rate)) / (TRIALS + 1), 4)

    # 稳健性：换 5 个随机种子重跑置换，看 p 值是否稳定
    seed_p = []
    for s in (1, 7, 42, 2026, 99991):
        rr = random.Random(s)
        nr = [one_trial(rr) for _ in range(TRIALS)]
        seed_p.append(round((1 + sum(1 for r in nr if r >= hit_rate)) / (TRIALS + 1), 4))

    top_targets = [
        {'package': t, 'new_links': c, 'indeg_early': indeg0[t]}
        for t, c in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[:12]
    ]

    return {
        'window': label,
        'early_nodes': base,
        'early_edges': len(g0['edges']),
        'late_nodes': len(names1),
        'late_edges': len(g1['edges']),
        'new_packages': len(new),
        'new_to_old_edges': n_edges,
        'new_edges_per_new_package': round(n_edges / len(new), 3) if new else 0,
        'obs_target_mean_indeg': obs_mean,
        'uniform_baseline_mean_indeg': uniform_mean,
        'pa_baseline_mean_indeg': pa_mean,
        'obs_over_uniform': round(obs_mean / uniform_mean, 2) if uniform_mean else 0,
        'top10_hit_rate_pct': hit_rate,
        'uniform_top10_expect_pct': 10.0,
        'permutation_null_mean_pct': null_mean,
        'permutation_null_sd': null_sd,
        'permutation_p': p,
        'seed_stability_p': seed_p,
        'top_targets': top_targets,
    }


def main():
    gs = {k: parse(v) for k, v in SNAPS.items()}
    overview = {k: degree_summary(g) for k, g in gs.items()}
    evals = [
        evolution(gs['2021'], gs['2023'], '2021→2023'),
        evolution(gs['2023'], gs['2026'], '2023→2026'),
    ]
    out = {
        'method': '三份冻结快照按同一口径建图；新包=晚快照有而早快照无；'
                  '只看新包连向早快照已存在包的边；hub 用早快照入度定义，避免循环论证；'
                  f'置换检验 {TRIALS} 次。',
        'snapshot_fingerprints': {
            k: {
                'sha256': g['sha256'],
                'bytes': g['bytes'],
                'records': g['records'],
                'path_excluded': g['path_excluded'],
                'unparsed': g['unparsed'],
            }
            for k, g in gs.items()
        },
        'overview': overview,
        'evolution': evals,
    }
    (ROOT / 'evolution_result.json').write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    print(json.dumps({
        'overview': {k: {kk: vv for kk, vv in v.items() if kk != 'indeg_hist'}
                     for k, v in overview.items()},
        'evolution': [{kk: vv for kk, vv in e.items() if kk != 'top_targets'} for e in evals],
    }, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
