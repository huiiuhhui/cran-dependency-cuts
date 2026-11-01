"""B: typed-edge ablation and descriptive, position-conditioned deletion references."""
import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
import networkx as nx

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'phase3_b'
OUT.mkdir(exist_ok=True)
SEED, REPEATS = 20261027, 100

def read(name):
    with (ROOT / name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

audit = json.loads((ROOT/'phase1_audit.json').read_text(encoding='utf-8'))
for name in ['nodes.csv','cran_required_edges.csv','cran_load_namespace_edges.csv','typed_edges.csv']:
    assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==audit['outputs'][name]['sha256']
names = [r['package'] for r in read('nodes.csv')]
ix = {n:i for i,n in enumerate(names)}
edges = [(ix[r['source']],ix[r['target']]) for r in read('cran_required_edges.csv')]
namespace = {(ix[r['source']],ix[r['target']]) for r in read('cran_load_namespace_edges.csv')}
removed = {i for i,e in enumerate(edges) if e not in namespace}
g = nx.DiGraph();g.add_nodes_from(range(len(names)));g.add_edges_from(edges)
order = list(nx.topological_sort(g))
pred = [[] for _ in names]
source_groups, target_groups = defaultdict(list), defaultdict(list)
for i,(u,v) in enumerate(edges):
    pred[v].append((u,i));source_groups[u].append(i);target_groups[v].append(i)

def ancestors(deleted):
    bits = [0]*len(names)
    for v in order:
        val = 0
        for u,i in pred[v]:
            if i not in deleted:val |= bits[u] | (1<<u)
        bits[v] = val
    return bits

base = ancestors(set()); reduced = ancestors(removed)
base_counts = [b.bit_count() for b in base]
lost = [a & ~b for a,b in zip(base,reduced)]
counts = [b.bit_count() for b in lost]
total = sum(counts)
assert total == 697982-672740
direct_lost = sum(bool(lost[v] & (1<<u)) for i,(u,v) in enumerate(edges) if i in removed)
union = 0
for bits in lost:union |= bits

def metrics(bits):
    changes = [a-b.bit_count() for a,b in zip(base_counts,bits)]
    ranked = sorted(changes,reverse=True)
    return dict(lost_pairs=sum(changes),changed_targets=sum(c>0 for c in changes),max_target_loss=ranked[0],
        top3_loss=sum(ranked[:3]),cpp11_loss=changes[ix['cpp11']])

actual = metrics(reduced)
actual.update(deleted_edges=len(removed),direct_pairs_lost=direct_lost,
              indirect_only_pairs_lost=total-direct_lost,changed_source_packages=union.bit_count(),
              target_count_with_removed_inedge=len({edges[i][1] for i in removed}))
rows=[]
for v,n in enumerate(names):
    if counts[v]:
        direct_removed = [u for u,i in pred[v] if i in removed]
        rows.append(dict(package=n,closure_before=base_counts[v],closure_after=reduced[v].bit_count(),
            lost_pairs=counts[v],removed_inedges=len(direct_removed),
            lost_direct_pairs=sum(bool(lost[v] & (1<<u)) for u in direct_removed)))
rows.sort(key=lambda r:(-r['lost_pairs'],r['package']))
with (OUT/'target_losses.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)

# At each target, deleted incoming edges may have overlapping upstream sets.
# Individual restoration is a marginal effect conditional on all other LinkingTo-only edges absent.
mechanisms=[]
for name in ['cpp11','RcppArmadillo','RcppEigen']:
    v=ix[name]; candidates=[(u,i) for u,i in pred[v] if i in removed]
    contributions=[]
    for u,i in candidates:
        additions=(reduced[u] | (1<<u)) & ~reduced[v]
        contributions.append(dict(source=names[u],new_target_dependents=additions.bit_count()))
    contributions.sort(key=lambda r:(-r['new_target_dependents'],r['source']))
    h=g.copy();h.remove_edges_from(edges[i] for i in removed if edges[i][1]!=v)
    restored=len(nx.ancestors(h,v))
    mechanisms.append(dict(target=name,removed_inedges=len(candidates),top_individual_restorations=contributions[:10],
        target_closure_if_only_its_deleted_inedges_restored=restored,
        sum_individual_restoration_gains=sum(r['new_target_dependents'] for r in contributions),
        union_restoration_gain=restored-reduced[v].bit_count()))

rng=random.Random(SEED)
controls={}
for kind,groups,endpoint in [('uniform',None,None),('source_matched',source_groups,0),('target_matched',target_groups,1)]:
    need=Counter(edges[i][endpoint] for i in removed) if endpoint is not None else None
    trials=[]
    for rep in range(REPEATS):
        if kind=='uniform':deleted=set(rng.sample(range(len(edges)),len(removed)))
        else:
            deleted=set()
            for node,k in sorted(need.items()):deleted.update(rng.sample(groups[node],k))
        assert len(deleted)==len(removed)
        if endpoint is not None:assert Counter(edges[i][endpoint] for i in deleted)==need
        trial=metrics(ancestors(deleted));trial['overlap_actual_deleted']=len(deleted & removed);trials.append(trial)
        if (rep+1)%25==0:print(kind,rep+1,flush=True)
    summary={}
    for key in trials[0]:
        values=sorted(t[key] for t in trials)
        summary[key]=dict(min=values[0],median=(values[49]+values[50])/2,max=values[-1],
            mean=sum(values)/len(values),at_least_observed=sum(v>=actual.get(key,0) for v in values) if key in actual else None)
    controls[kind]=dict(summary=summary,trials=trials)

result=dict(seed=SEED,repeats=REPEATS,networkx_version=nx.__version__,snapshot_sha256=audit['source_sha256'],
    definition='Remove package pairs present only through LinkingTo; pairs also in Depends/Imports remain. Closures exclude self.',
    actual=actual,top_losses=rows[:15],mechanisms=mechanisms,controls=controls,
    control_scope='Descriptive edge deletion references on the fixed graph; no package failure simulation, no causal inference. Matched controls draw from ALL edges, including LinkingTo-only edges; source and target counts are matched separately, never simultaneously.')
(OUT/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
print(json.dumps({k:v for k,v in result.items() if k!='controls'},ensure_ascii=False,indent=2))
print(json.dumps({k:v['summary'] for k,v in controls.items()},ensure_ascii=False,indent=2))
