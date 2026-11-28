"""Build a self-contained deliverable, without installed tools or browser bundles."""
import hashlib, json, pathlib, zipfile
root=pathlib.Path(__file__).resolve().parents[1]
dest=root.parent/'taichung_air_collector.zip'
excluded_parts={'__pycache__','.pytest_cache','.venv','.git','.cache'}
excluded_names={'live_baseline.json','index.html','script_2.js','readable.js','browser_state.txt','network.json','website.png'}
files=[p for p in root.rglob('*') if p.is_file() and not excluded_parts.intersection(p.relative_to(root).parts)
       and not (p.parent.name=='evidence' and p.name in excluded_names)
       and p.name!='live_baseline.json' and not p.name.endswith('.pyc') and p.name!='.collector.lock']
with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in sorted(files):
        z.write(p,p.relative_to(root.parent))
with zipfile.ZipFile(dest) as z:
    assert z.testzip() is None
print(json.dumps(dict(archive=str(dest),files=len(files),bytes=dest.stat().st_size,
    sha256=hashlib.sha256(dest.read_bytes()).hexdigest()),ensure_ascii=False,indent=2))
