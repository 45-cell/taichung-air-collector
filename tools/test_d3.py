import functools, http.server, threading, pathlib, json
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parents[1]
handler=functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root))
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    with sync_playwright() as p:
        b=p.chromium.launch(channel='chrome',headless=True)
        page=b.new_page(timezone_id='Asia/Taipei')
        page.goto(f'http://127.0.0.1:{server.server_port}/examples/load_data.html')
        page.wait_for_function('window.loadedRows || window.loadError',timeout=60000)
        result=page.evaluate('''() => ({error:window.loadError ?? null,
            rows:window.loadedRows?.length,
            missingOzonePreserved:window.loadedRows?.every(r=>r.o3===null),
            idsUnique: new Set(window.loadedRows?.map(r=>r.station_id)).size===window.loadedRows?.length,
            numericPM25:window.loadedRows?.some(r=>typeof r.pm25==='number'),
            validTimes:window.loadedRows?.every(r=>!isNaN(r.observedTime.getTime()))})''')
        assert result['error'] is None and result['rows']>0 and all(result[k] for k in ('missingOzonePreserved','idsUnique','numericPM25','validTimes'))
        (root/'docs/d3_validation.json').write_text(json.dumps(result,indent=2),encoding='utf8')
        page.screenshot(path=str(root/'docs/evidence/d3_preview.png'),full_page=True)
        print(result)
        b.close()
finally:
    server.shutdown()
