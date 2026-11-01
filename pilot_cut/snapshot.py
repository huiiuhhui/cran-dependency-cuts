"""时间快照：取 Posit Package Manager 按日期冻结的 CRAN 源包索引，按第一阶段同一口径建主图，重跑逐步选择 K=20。
口径：排除带 Path 的记录；Depends+Imports+LinkingTo；只保留索引内目标；同包对去重；R 不作节点。
用法：python snapshot.py 日期（如 2021-11-01）"""
import gzip, hashlib, json, re, sys, time, urllib.request
from pathlib import Path
from cutlib import Net
date = sys.argv[1]; K = 20
d = Path(__file__).resolve().parent / 'snapshots' / date; d.mkdir(parents=True, exist_ok=True)
gz = d / 'PACKAGES.gz'
url = f'https://packagemanager.posit.co/cran/{date}/src/contrib/PACKAGES.gz'
if not gz.exists():
    gz.write_bytes(urllib.request.urlopen(url, timeout=120).read())
raw = gz.read_bytes()
records, cur, last = [], {}, None
for line in gzip.decompress(raw).decode('utf-8').splitlines() + ['']:
    if not line.strip():
        if cur: records.append(cur)
        cur, last = {}, None
    elif line[0].isspace(): cur[last] += ' ' + line.strip()
    else:
        k, _, v = line.partition(':'); cur[k] = v.strip(); last = k
recs = [r for r in records if not r.get('Path')]
names = [r['Package'] for r in recs]
assert len(names) == len(set(names))
present = set(names); pat = re.compile(r'^([A-Za-z][A-Za-z0-9.]*)\s*(?:\(([^()]*)\))?$')
edges, bad = set(), 0
for r in recs:
    for f in ('Depends', 'Imports', 'LinkingTo'):
        for tok in filter(None, (t.strip() for t in r.get(f, '').split(','))):
            m = pat.fullmatch(tok)
            if not m: bad += 1; continue
            t = m.group(1)
            if t != 'R' and t in present and t != r['Package']: edges.add((r['Package'], t))
N = Net(names, sorted(edges)); base = N.pairs
greedy = []
for k in range(K):
    t = time.time()
    cand = [(u, v) for u in range(len(names)) for v in N.out[u]]
    best = max(cand, key=lambda e: N.loss({e}))
    g = N.apply({best}); greedy.append({'edge': N.ename(best), 'gain': g, 'cum_loss': base - N.pairs})
    print(date, k + 1, greedy[-1], round(time.time() - t), 's', flush=True)
cur = json.load(open(Path(__file__).resolve().parent / 'results.json', encoding='utf-8'))['main']['greedy']
cur_set = {g['edge'] for g in cur}
out = {'date': date, 'url': url, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw),
       'records': len(records), 'path_records_excluded': len(records) - len(recs), 'unparsed_tokens': bad,
       'nodes': len(names), 'edges': len(edges), 'reachable_pairs': base,
       'greedy_pct': round(100 * greedy[-1]['cum_loss'] / base, 2), 'greedy': greedy,
       'overlap_with_2026_greedy': sorted(cur_set & {g['edge'] for g in greedy})}
json.dump(out, open(d / 'result.json', 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in out.items() if k != 'greedy'}, ensure_ascii=False))
