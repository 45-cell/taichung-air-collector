import hashlib, json, pathlib, sys
from datetime import datetime
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from src.utils import TZ, write_json

root=pathlib.Path(__file__).resolve().parents[1]
folder=root/'docs/evidence'
items=[]
for p in sorted(folder.glob('*')):
    if p.suffix not in ('.json','.html','.js') or p.name in ('manifest.json','readable.js'):
        continue
    b=p.read_bytes()
    entry=dict(file=p.name,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),
        saved_at=datetime.fromtimestamp(p.stat().st_mtime,TZ).isoformat())
    if p.suffix=='.json' and p.name not in ('runtime.json','network.json'):
        obj=json.loads(b)
        entry.update(type=type(obj).__name__)
        if isinstance(obj,list):
            entry.update(records=len(obj),first_record_keys=list(obj[0]) if obj else [])
        elif isinstance(obj,dict):
            entry.update(keys=list(obj),status=obj.get('status'))
    items.append(entry)
write_json(folder/'manifest.json',dict(origin='https://wot.moenv.gov.tw/',evidence=items,
    note='HTML/JS full snapshots are local inspection files and ignored by Git; hashes retained. API JSON evidence is real.'))
source=(folder/'readable.js').read_text(encoding='utf8').splitlines()
snippets=[]
for start,end in [(2729,2755),(2850,2875),(2900,2940),(3758,3785),(8338,8370),(9770,9790),(11265,11319)]:
    snippets.append(dict(start_line=start+1,end_line=end,text='\n'.join(source[start:end])))
write_json(folder/'source_excerpts.json',dict(source='bundles/js/index/common (see network/manifest)',excerpts=snippets))
if (folder/'network.json').exists():
    from urllib.parse import urlsplit
    network=json.loads((folder/'network.json').read_text(encoding='utf8'))
    write_json(folder/'public_network.json',[r for r in network if urlsplit(r['url']).hostname=='wot.moenv.gov.tw' and r['method']=='GET'])
print('Evidence indexed:',len(items))
