"""Build declared dependency tables and validate coverage; no network hypothesis tests."""
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
import collections
import networkx as nx

ROOT=Path(__file__).resolve().parent
raw=(ROOT/'PACKAGES.gz').read_bytes()
text=gzip.decompress(raw).decode('utf-8')
records=[];current={};last=None
for line in text.splitlines()+['']:
 if not line.strip():
  if current:records.append(current)
  current={};last=None
 elif line[0].isspace():
  assert last,'Continuation without a field'
  current[last]+=' '+line.strip()
 else:
  key,sep,value=line.partition(':')
  assert sep,repr(line)
  assert key not in current,(current.get('Package'),key)
  current[key]=value.strip();last=key

raw_records=records
# The index also appends Recommended entries for specific R release directories.
# Use the generic src/contrib entries, and retain the variants as provenance.
path_variants=[r for r in raw_records if r.get('Path')]
records=[r for r in raw_records if not r.get('Path')]
(ROOT/'index_path_variants.json').write_text(json.dumps(path_variants,ensure_ascii=False,indent=2),encoding='utf-8',newline='\n')
names=[r['Package'] for r in records]
assert len(names)==len(set(names)),'Duplicate package names in snapshot'
assert all(r.get('Version') for r in records)
present=set(names)
fields={'Depends':'required_load','Imports':'required_namespace','LinkingTo':'build_headers','Suggests':'optional','Enhances':'enhancement'}
edges=[];runtime=[];errors=[]
pattern=re.compile(r'^([A-Za-z][A-Za-z0-9.]*)\s*(?:\(([^()]*)\))?$')
for r in records:
 for kind,layer in fields.items():
  for token in filter(None,(t.strip() for t in r.get(kind,'').split(','))):
   match=pattern.fullmatch(token)
   if not match:
    errors.append({'package':r['Package'],'field':kind,'token':token});continue
   target,constraint=match.groups()
   e={'source':r['Package'],'source_version':r['Version'],'target':target,'dependency_type':kind,'layer':layer,'constraint':constraint or '', 'target_in_snapshot':int(target in present)}
   if target=='R':runtime.append(e)
   else:edges.append(e)

assert not errors,errors[:10]
def write_csv(name,rows,columns):
 with (ROOT/name).open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=columns,lineterminator='\n');w.writeheader();w.writerows(rows)

node_columns=['package','version','priority','os_type','needs_compilation','license']
nodes=[dict(zip(node_columns,[r['Package'],r['Version'],r.get('Priority',''),r.get('OS_type',''),r.get('NeedsCompilation',''),r.get('License','')])) for r in records]
write_csv('nodes.csv',nodes,node_columns)
columns=['source','source_version','target','dependency_type','layer','constraint','target_in_snapshot']
write_csv('declared_edges.csv',edges,columns)
groups=collections.defaultdict(list)
for e in edges:groups[(e['source'],e['target'],e['dependency_type'])].append(e)
aggregated=[]
for (source,target,kind),items in sorted(groups.items()):
 aggregated.append({'source':source,'target':target,'dependency_type':kind,'constraints':json.dumps(sorted(set(e['constraint'] for e in items)),ensure_ascii=False),'declaration_count':len(items)})
write_csv('typed_edges.csv',aggregated,['source','target','dependency_type','constraints','declaration_count'])
write_csv('r_runtime_requirements.csv',runtime,columns)
required=[e for e in edges if e['dependency_type'] in ['Depends','Imports','LinkingTo']]
internal=[e for e in required if e['target_in_snapshot']]
boundary=[e for e in required if not e['target_in_snapshot']]
write_csv('required_boundary_edges.csv',boundary,columns)
simple=sorted(set((e['source'],e['target']) for e in internal))
write_csv('cran_required_edges.csv',[{'source':s,'target':t} for s,t in simple],['source','target'])
G=nx.DiGraph()
G.graph.update(scope='CRAN indexed packages only; declared Depends, Imports and LinkingTo; A depends on B => A -> B',snapshot_sha256=hashlib.sha256(raw).hexdigest())
for node in nodes:G.add_node(node['package'],**{k:v for k,v in node.items() if k!='package'})
for source,target in simple:
 declarations=[e for kind in ['Depends','Imports','LinkingTo'] for e in groups.get((source,target,kind),[])]
 G.add_edge(source,target,dependency_types='|'.join(sorted(set(e['dependency_type'] for e in declarations))),constraints=json.dumps([{'type':e['dependency_type'],'range':e['constraint']} for e in declarations],ensure_ascii=False))
nx.write_graphml(G,ROOT/'cran_required.graphml')
runtime_pairs=sorted(set((e['source'],e['target']) for e in internal if e['dependency_type'] in ['Depends','Imports']))
write_csv('cran_load_namespace_edges.csv',[{'source':s,'target':t} for s,t in runtime_pairs],['source','target'])
counts={kind:{'typed_edges':sum(e['dependency_type']==kind for e in edges),'outside_index':sum(e['dependency_type']==kind and not e['target_in_snapshot'] for e in edges)} for kind in fields}
by_target={}
for e in boundary:
 by_target.setdefault(e['target'],set()).add(e['source'])
summary={
 'source_sha256':hashlib.sha256(raw).hexdigest(),
 'model':'One node per package in frozen CRAN source index; A -> B means A declares dependency on B; latest indexed source release, not all historical versions or a resolved installation',
 'raw_index_records':len(raw_records),'path_specific_records_excluded':len(path_variants),'records':len(records),'duplicate_package_names':len(names)-len(present),'parse_errors':len(errors),
 'edge_counts_by_type':counts,'required_internal_typed_edges':len(internal),'required_internal_simple_edges':len(simple),'required_boundary_typed_edges':len(boundary),'boundary_target_count':len(by_target),'boundary_targets':{k:len(v) for k,v in sorted(by_target.items())},
 'r_runtime_requirements':len(runtime),'self_loops':[s for s,t in simple if s==t],
 'repeated_typed_pairs':sum(len(es)>1 for es in groups.values()),'extra_declarations_for_repeated_typed_pairs':sum(len(es)-1 for es in groups.values()),
 'constraints_retained':sum(bool(e['constraint']) for e in edges),
 'validation':{'node_ids_unique':len(names)==len(present),'all_internal_endpoints_in_nodes':all(s in present and t in present for s,t in simple),'aggregated_typed_pairs_unique':len(aggregated)==len(groups),'all_declarations_retained':sum(e['declaration_count'] for e in aggregated)==len(edges),'graph_nodes_match_node_table':G.number_of_nodes()==len(nodes),'graph_edges_match_simple_table':G.number_of_edges()==len(simple),'no_package_code_executed':True},
 'load_namespace_only_simple_edges':len(runtime_pairs),
 'scope_limitations':['Boundary targets have no outgoing metadata here, and must not be silently treated as zero-dependency packages.','Primary induced graph excludes boundary targets, including base R packages; it is not the full R ecosystem.','Version constraints are preserved but not solved.','The R runtime is a node attribute, not a package node.','Depends/Imports/LinkingTo baseline; all types preserved, and Suggests/Enhances excluded from baseline.','No package ranking, power-law claim, community result or failure-propagation inference in phase 1.']}
(ROOT/'phase1_validation.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8',newline='\n')
assert all(summary['validation'].values())
print(json.dumps({k:v for k,v in summary.items() if k!='boundary_targets'},ensure_ascii=True))
