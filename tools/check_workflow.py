"""Download official actionlint release, verify its checksum, lint workflow."""
import hashlib, io, json, pathlib, ssl, subprocess, urllib.request, zipfile

root=pathlib.Path(__file__).resolve().parents[1]
out=root/'tools/.cache'
out.mkdir(parents=True,exist_ok=True)
ctx=ssl.create_default_context()
ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':'TaichungAirCollector-validation'})
    return urllib.request.urlopen(req,context=ctx,timeout=60).read()
release=json.loads(get('https://api.github.com/repos/rhysd/actionlint/releases/latest'))
asset=next(x for x in release['assets'] if x['name'].endswith('windows_amd64.zip'))
checks=next(x for x in release['assets'] if x['name'].endswith('checksums.txt'))
body=get(asset['browser_download_url'])
digest=hashlib.sha256(body).hexdigest()
assert any(line.split()[0]==digest and line.split()[-1].lstrip('*')==asset['name'] for line in get(checks['browser_download_url']).decode().splitlines())
z=zipfile.ZipFile(io.BytesIO(body))
exe=out/'actionlint.exe'
exe.write_bytes(z.read('actionlint.exe'))
r=subprocess.run([str(exe),'-color','-shellcheck=','-pyflakes=',str(root/'.github/workflows/collect.yml')],capture_output=True,text=True)
result=dict(version=release['tag_name'],sha256=digest,exit_code=r.returncode,stdout=r.stdout,stderr=r.stderr,
            scope='GitHub workflow syntax/expressions/actions static analysis; no hosted workflow execution')
(root/'docs/workflow_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(result,ensure_ascii=False,indent=2))
raise SystemExit(r.returncode)
