import ssl, urllib.request, pathlib, re, json
from urllib.parse import urljoin

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/evidence'
OUT.mkdir(parents=True, exist_ok=True)
ctx = ssl.create_default_context()
# Python 3.13 strict mode rejects the interception CA; verification remains on.
ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT

def fetch(url, name):
    with urllib.request.urlopen(url, context=ctx, timeout=60) as r:
        b = r.read()
        (OUT / name).write_bytes(b)
        print(r.status, url, len(b), flush=True)
        return b.decode('utf-8', errors='replace')

if __name__ == '__main__':
    html = fetch('https://wot.moenv.gov.tw/', 'index.html')
    for i, url in enumerate(re.findall(r'<script[^>]*src=[\"\x27]([^\"\x27]+)', html)):
        print(i, url)
        if 'wot' in urljoin('https://wot.moenv.gov.tw/', url):
            fetch(urljoin('https://wot.moenv.gov.tw/', url), f'script_{i}.js')
