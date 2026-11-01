"""Fetch bounded, public metadata only. No package code is installed or run."""
import concurrent.futures
from datetime import datetime,timezone,timedelta
import hashlib
import json
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parent
ROOT.mkdir(exist_ok=True)
URLS={
 'cran_packages':'https://cran.r-project.org/src/contrib/PACKAGES.gz',
 'pypi_docs':'https://docs.pypi.org/api/json/',
 'zenodo_npm':'https://zenodo.org/api/records/1193578',
 'zenodo_seven':'https://zenodo.org/api/records/808273',
}

def fetch(item):
 name,url=item;record={'name':name,'requested_url':url}
 try:
  with requests.get(url,timeout=35,stream=True) as r:
   record.update(status=r.status_code,url=r.url,headers={k:r.headers.get(k) for k in ['Content-Type','Last-Modified','ETag']})
   chunks=[];size=0
   for chunk in r.iter_content(1024*1024):
    size+=len(chunk)
    if size>15_000_000:raise RuntimeError('Source-probe budget exceeded')
    chunks.append(chunk)
   raw=b''.join(chunks)
  record.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),retrieved_at_utc=datetime.now(timezone.utc).isoformat(),retrieved_at_shanghai=datetime.now(timezone(timedelta(hours=8))).isoformat())
  dest=ROOT/('PACKAGES.gz' if name=='cran_packages' and r.ok else name+'.response')
  dest.write_bytes(raw)
  if name.startswith('zenodo') and r.ok:
   j=json.loads(raw);record['title']=j.get('metadata',{}).get('title');record['files']=[{k:f.get(k) for k in ['key','size','checksum','links']} for f in j.get('files',[])]
 except Exception as e:record['error']=str(e)
 return record

if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:records=list(pool.map(fetch,URLS.items()))
 (ROOT/'source_manifest.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8',newline='\n')
 for r in records:print(json.dumps(r,ensure_ascii=True))
