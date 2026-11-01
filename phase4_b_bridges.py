"""Paired edge ablation/restoration: distinguish redundancy from amplification."""
import csv
import hashlib
import json
from pathlib import Path
import networkx as nx

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'phase4_b';OUT.mkdir(exist_ok=True)
audit=json.loads((ROOT/'phase1_audit.json').read_text(encoding='utf-8'))
def read(name):
    assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==audit['outputs'][name]['sha256']
    with (ROOT/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
names=[r['package'] for r in read('nodes.csv')]
g=nx.DiGraph();g.add_nodes_from(names);g.add_edges_from((r['source'],r['target']) for r in read('cran_required_edges.csv'))
h=nx.DiGraph();h.add_nodes_from(names);h.add_edges_from((r['source'],r['target']) for r in read('cran_load_namespace_edges.csv'))
removed=set(g.edges)-set(h.edges)
prior=json.loads((ROOT/'phase3_b/results.json').read_text(encoding='utf-8'))
paired=[]
for mechanism in prior['mechanisms']:
    v=mechanism['target'];before=set(nx.ancestors(g,v));after=set(nx.ancestors(h,v))
    candidates=sorted(u for u,w in removed if w==v) if v=='cpp11' else [r['source'] for r in mechanism['top_individual_restorations']]
    for u in candidates:
        attrs=dict(g[u][v]);g.remove_edge(u,v)
        remaining=set(nx.ancestors(g,v));delete_loss=len(before-remaining)
        alternate=nx.shortest_path(g,u,v) if nx.has_path(g,u,v) else None
        g.add_edge(u,v,**attrs)
        h.add_edge(u,v);restored=set(nx.ancestors(h,v));h.remove_edge(u,v)
        assert remaining<=before and after<=restored and restored<=before
        paired.append(dict(source=u,target=v,full_graph_deletion_loss=delete_loss,
                           reduced_graph_restoration_gain=len(restored-after),alternate_path_after_deletion=alternate))

# Full-network context: losses from removing groups need not equal summed single-edge losses.
groups=[]
for sources in [['isoband'],['tidyr'],['isoband','tidyr'],['isoband','tidyr','tzdb','vroom','readr','timechange']]:
    target='cpp11';es=[(u,target) for u in sources];assert all(e in removed for e in es)
    base=set(nx.ancestors(g,target));g.remove_edges_from(es)
    loss=len(base-set(nx.ancestors(g,target)));g.add_edges_from(es)
    baseline=set(nx.ancestors(h,target));h.add_edges_from(es)
    gain=len(set(nx.ancestors(h,target))-baseline);h.remove_edges_from(es)
    groups.append(dict(sources=sources,target=target,full_graph_group_deletion_loss=loss,reduced_graph_group_restoration_gain=gain))

cpp=[r for r in paired if r['target']=='cpp11']
result=dict(snapshot_sha256=audit['source_sha256'],scope='Target-specific ancestor coverage, not whole-network loss or real failure.',
    paired_edges=paired,groups=groups,
    cpp11_summary=dict(tested=len(cpp),zero_single_deletion_loss=sum(r['full_graph_deletion_loss']==0 for r in cpp),
        sum_single_deletion_losses=sum(r['full_graph_deletion_loss'] for r in cpp),
        sum_single_restoration_gains=sum(r['reduced_graph_restoration_gain'] for r in cpp)),
    checks=dict(original_edges_restored=set(g.edges)==set(h.edges)|removed,
                original_graph_dag=nx.is_directed_acyclic_graph(g),reduced_graph_dag=nx.is_directed_acyclic_graph(h)))
assert all(result['checks'].values())
(OUT/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
print(json.dumps(dict(cpp11_summary=result['cpp11_summary'],groups=groups,
    selected=[r for r in paired if r['source'] in ['isoband','tidyr','forecast','lme4']]),ensure_ascii=False,indent=2))
