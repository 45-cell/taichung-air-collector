import json, pathlib, time, sys
from playwright.sync_api import sync_playwright

out = pathlib.Path(__file__).resolve().parents[1] / 'docs/evidence'
events = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel='chrome', headless=True)
    context = browser.new_context(timezone_id='Asia/Taipei')
    page = context.new_page()
    def response(r):
        if 'wot.moenv.gov.tw' in r.url and r.request.resource_type in ('xhr', 'fetch'):
            e = dict(url=r.url, method=r.request.method, status=r.status,
                     resource_type=r.request.resource_type)
            events.append(e)
            try:
                data = r.json()
                name = f'network_{len(events):03}.json'
                (out/name).write_text(json.dumps(data, ensure_ascii=False), encoding='utf8')
                e['body_file'] = name
                print(e, flush=True)
            except Exception:
                print(e, flush=True)
    page.on('response', response)
    page.goto('https://wot.moenv.gov.tw/', wait_until='domcontentloaded', timeout=90000)
    page.wait_for_timeout(20000)
    (out/'browser_state.txt').write_text(page.locator('body').inner_text(), encoding='utf8')
    (out/'runtime.json').write_text(json.dumps(page.evaluate('({layer_root:window.layer_root,api_url:window.api_url})'),ensure_ascii=False,indent=2),encoding='utf8')
    (out/'network.json').write_text(json.dumps(events, ensure_ascii=False,indent=2),encoding='utf8')
    page.screenshot(path=str(out/'website.png'))
    browser.close()
