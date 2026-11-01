"""Cross-check raw DCF with a separate standard-library parser and reload the graph."""
import csv
from email.parser import HeaderParser
import gzip
import hashlib
import json
from pathlib import Path
import re
import networkx as nx

ROOT=Path(__file__).resolve().parent
raw=(ROOT/'PACKAGES.gz').read_bytes()
blocks=re.split(r'\n\s*\n',gzip.decompress(raw).decode('utf-8').strip())
parser=HeaderParser()
source={}
for block in blocks:
 item=parser.parsestr(block)
 if item.get('Path'):continue
 assert item['Package'] not in source
 source[item['Package']]=item
edges=set()
for name,item in source.items():
 for field in ['Depends','Imports','LinkingTo']:
  # Version clauses have no role in this package-level edge-set check.
  value=re.sub(r'\([^)]*\)','',item.get(field,''))
  for dep in value.split(','):
   dep=dep.strip()
   if dep and dep!='R' and dep in source:edges.add((name,dep))
with (ROOT/'nodes.csv').open(encoding='utf-8',newline='') as f:nodes={r['package']:r for r in csv.DictReader(f)}
G=nx.read_graphml(ROOT/'cran_required.graphml')
checks={'raw_source_node_names_equal_csv':set(source)==set(nodes),'versions_equal':all(source[k]['Version']==nodes[k]['version'] for k in source),'raw_source_edges_equal_graphml':edges==set(G.edges),'graphml_node_names_equal_csv':set(G)==set(nodes),'directed_graph':G.is_directed()}
assert all(checks.values()),checks
outputs={name:{'bytes':(ROOT/name).stat().st_size,'sha256':hashlib.sha256((ROOT/name).read_bytes()).hexdigest()} for name in ['nodes.csv','declared_edges.csv','typed_edges.csv','cran_required_edges.csv','cran_required.graphml','cran_load_namespace_edges.csv','required_boundary_edges.csv','r_runtime_requirements.csv','index_path_variants.json']}
out={'checks':checks,'nodes':len(G),'edges':G.number_of_edges(),'source_sha256':hashlib.sha256(raw).hexdigest(),'outputs':outputs,'scope':'Data and graph construction audit only; no substantive network analysis'}
(ROOT/'phase1_audit.json').write_text(json.dumps(out,indent=2),encoding='utf-8',newline='\n')
print(json.dumps({k:v for k,v in out.items() if k!='outputs'}))
