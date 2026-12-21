"""Visit every contract on the real feed and print what the page says. Usage: contracts.py <html> <outdir> [ws]"""
import sys, os, json, time
from playwright.sync_api import sync_playwright
html, out = sys.argv[1:3]; ws = sys.argv[3] if len(sys.argv) > 3 else None; os.makedirs(out, exist_ok=True)
with sync_playwright() as p:
    kw = dict(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    if not ws: kw['proxy'] = {'server': os.environ['HTTPS_PROXY']}
    b = p.chromium.launch(**kw); ctx = b.new_context(bypass_csp=bool(ws and '127.0.0.1' in ws), viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='zh-TW', timezone_id='Asia/Taipei'); pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:400])); pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
    if ws: pg.add_init_script('window.TXO_WS_URL=%s' % json.dumps(ws))
    pg.goto('file://' + os.path.abspath(html)); pg.wait_for_selector('#tqBody .cell', timeout=20000); time.sleep(1); c = pg.locator('#contractChips .chip')
    for i in range(c.count()):
        t0 = time.time(); c.nth(i).tap(); name = c.nth(i).text_content(); pg.wait_for_function('(n)=>document.getElementById("status").textContent.indexOf(n)===0&&!document.getElementById("tq").hidden', arg=name.split()[0], timeout=9000) if True else None; dt = time.time() - t0; time.sleep(1.2)
        st = pg.eval_on_selector('#status', 'e=>e.textContent'); wn = pg.eval_on_selector('#stale', 'e=>e.hidden?"":e.textContent'); rows = pg.eval_on_selector_all('#tqBody tr', 'a=>a.filter(r=>r.querySelector(".k")).map(r=>[r.querySelector(".k").textContent,r.querySelector(".call").textContent,r.querySelector(".put").textContent])')
        print('== %s (%.1f s)\n   %s\n   %s' % (name, dt, st, wn)); mid = len(rows) // 2; print('   ', rows[mid - 3:mid + 4])
    pg.screenshot(path=out + '/last.png'); print('errors', errs); b.close()
