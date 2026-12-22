"""Keep the public settlement page open through 13:00-13:34 and report what it collected. Usage: fulltime.py <url> <outdir> [webkit]"""
import sys, time, json, os
from playwright.sync_api import sync_playwright
url, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True); sod = lambda: (time.time() + 28800) % 86400
with sync_playwright() as p:
    b = p.webkit.launch() if len(sys.argv) > 3 else p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox']); pg = b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, locale='zh-TW').new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200])); pg.add_init_script('window.TXO_DEBUG=1;'); pg.goto(url)
    for t in (46790, 46830, 47100, 47700, 48290, 48312, 48420, 48590, 48615, 48640, 48700, 48820):
        while sod() < t: pg.wait_for_timeout(250)
        r = pg.evaluate('''()=>{var G=TXO_DEBUG,L=G.L,D=L.D,g=function(i){var e=document.getElementById(i);return e.closest("[hidden]")?"":e.textContent;};return {S:L.S,sec:L.sec,n:D.s.filter(function(x){return x!=null;}).length,up:G.steps(),miss:D.s.map(function(x,i){return x==null&&i<G.steps()?i:-1;}).filter(function(i){return i>=0;}),c:D.c,src:D.src,s:D.s,b1:g("b1"),b2:g("b2"),l2:g("l2"),r2:g("r2"),note:g("note"),warn:g("warn"),live:g("liveTxt")};}''')
        s = r.pop('s'); print(time.strftime('%H:%M:%S', time.gmtime(sod())), json.dumps(r, ensure_ascii=False)[:700], flush=True); json.dump(s, open(out + '/samples.json', 'w')); pg.screenshot(path=out + '/%d.png' % t, full_page=True)
    print('errors', errs[:3]); b.close()
