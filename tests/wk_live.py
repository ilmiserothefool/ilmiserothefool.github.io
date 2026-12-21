"""The real feed in WebKit (the engine of every iPhone browser). Usage: wk_live.py <url> <outdir> [seconds]"""
import sys, os, json, time
from playwright.sync_api import sync_playwright
url, out = sys.argv[1:3]; secs = float(sys.argv[3]) if len(sys.argv) > 3 else 6; os.makedirs(out, exist_ok=True)
with sync_playwright() as p:
    b = p.webkit.launch(proxy={'server': os.environ['HTTPS_PROXY'], 'bypass': '127.0.0.1'}); pg = b.new_context(**p.devices['iPhone 15'], locale='zh-TW', timezone_id='Asia/Taipei').new_page(); pg.on('console', lambda m: print('console', m.type, m.text[:300])); pg.on('pageerror', lambda e: print('error', str(e)[:300])); pg.on('requestfailed', lambda r: print('failed', r.url[:100], r.failure))
    pg.add_init_script('window.TXO_DEBUG=1'); t0 = time.time(); pg.goto(url)
    try: pg.wait_for_selector('#tqBody .cell', timeout=20000); print('table after %.2f s' % (time.time() - t0))
    except Exception: print('no table')
    pg.evaluate("document.getElementById('livePanel').open=true"); time.sleep(secs); print(pg.evaluate('[TXO_DEBUG.Feed.st.state,TXO_DEBUG.Feed.st.lastErr,TXO_DEBUG.Feed.st.total,TXO_DEBUG.cost()]'), pg.eval_on_selector('#status', 'e=>e.textContent'), '|', pg.eval_on_selector('#liveTxt', 'e=>e.textContent'), '|', pg.eval_on_selector_all('#stats dt', 'a=>a.map(e=>e.textContent+": "+e.nextSibling.textContent).join(" / ")')); pg.screenshot(path=out + '/wk_live.png'); b.close()
