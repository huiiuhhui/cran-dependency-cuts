"""Explore the frozen induced dependency DAG; never fetch or execute packages."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
import networkx as nx

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'phase2'
OUT.mkdir(exist_ok=True)

def read(name):
    with (ROOT / name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

names = [r['package'] for r in read('nodes.csv')]
index = {v: i for i, v in enumerate(names)}
audit = json.loads((ROOT / 'phase1_audit.json').read_text(encoding='utf-8'))
for name in ['nodes.csv', 'cran_required_edges.csv', 'cran_load_namespace_edges.csv', 'required_boundary_edges.csv']:
    assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == audit['outputs'][name]['sha256']

def quantiles(values):
    values = sorted(values)
    return {str(q): values[round((len(values)-1)*q)] for q in [0, .25, .5, .75, .9, .95, .99, 1]}

def explore(filename, label):
    g = nx.DiGraph()
    g.add_nodes_from(names)
    g.add_edges_from((r['source'], r['target']) for r in read(filename))
    assert nx.is_directed_acyclic_graph(g)
    order = list(nx.topological_sort(g))
    descendants, ancestors, depth = {}, {}, {}
    for u in reversed(order):
        bits = 0
        for v in g.successors(u):
            bits |= (1 << index[v]) | descendants[v]
        descendants[u] = bits
        depth[u] = max((depth[v]+1 for v in g.successors(u)), default=0)
    for u in order:
        bits = 0
        for v in g.predecessors(u):
            bits |= (1 << index[v]) | ancestors[v]
        ancestors[u] = bits
    # Cross-check exact reachability using an independent traversal on varied nodes.
    checks = sorted(set(names[::503] + sorted(names, key=lambda u: -ancestors[u].bit_count())[:10]))
    for u in checks:
        assert ancestors[u].bit_count() == len(nx.ancestors(g, u))
        assert descendants[u].bit_count() == len(nx.descendants(g, u))
    assert sum(b.bit_count() for b in ancestors.values()) == sum(b.bit_count() for b in descendants.values())
    rows = [dict(package=u, direct_dependencies=g.out_degree(u), direct_dependents=g.in_degree(u),
                 dependency_closure=descendants[u].bit_count(), dependent_closure=ancestors[u].bit_count(), depth=depth[u]) for u in names]
    with (OUT / (label + '_nodes.csv')).open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
    top = lambda field: sorted(rows, key=lambda r: (-r[field], r['package']))[:20]
    weak = sorted((len(c) for c in nx.weakly_connected_components(g)), reverse=True)
    summary = dict(nodes=len(g), edges=g.number_of_edges(), dag=True,
        weak_components=len(weak), largest_weak=weak[0], isolates=nx.number_of_isolates(g),
        zero_indegree=sum(g.in_degree(u)==0 for u in g), zero_outdegree=sum(g.out_degree(u)==0 for u in g),
        quantiles={key: quantiles([r[key] for r in rows]) for key in rows[0] if key != 'package'},
        depth_counts=dict(sorted(Counter(depth.values()).items())),
        longest_path=nx.dag_longest_path(g),
        top_direct=top('direct_dependents'), top_transitive=top('dependent_closure'),
        top10_direct_edge_share=sum(r['direct_dependents'] for r in top('direct_dependents')[:10])/g.number_of_edges(),
        traversal_checks=len(checks), reachability_pairs=sum(b.bit_count() for b in descendants.values()))
    return summary, {r['package']: r for r in rows}

main, a = explore('cran_required_edges.csv', 'required')
namespace, b = explore('cran_load_namespace_edges.csv', 'namespace')
boundary = read('required_boundary_edges.csv')
boundary_sources = {r['source'] for r in boundary}
targets = Counter(r['target'] for r in boundary)
comparison = sorted([dict(package=u, main=a[u]['dependent_closure'], namespace=b[u]['dependent_closure'],
                         difference=a[u]['dependent_closure']-b[u]['dependent_closure']) for u in names],
                    key=lambda r: (-r['difference'], r['package']))
assert all(r['difference'] >= 0 for r in comparison)
result = dict(snapshot_sha256=audit['source_sha256'], scope='Frozen CRAN induced declared-dependency graph; closure excludes self; no failure or causal claims.',
    required=main, namespace=namespace,
    boundary=dict(declarations=len(boundary), targets=len(targets), source_packages=len(boundary_sources),
                  top_targets=targets.most_common(15), isolates_with_external_required=sum(a[u]['direct_dependencies']==a[u]['direct_dependents']==0 for u in boundary_sources)),
    comparison=dict(largest_closure_differences=comparison[:20], changed_closures=sum(r['difference']>0 for r in comparison)))
(OUT / 'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
