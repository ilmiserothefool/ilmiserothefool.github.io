"""Keep the real page open across a session start and log what it shows. Usage: open_watch.py <html_or_url> <outdir> <until HH:MM:SS> [HH:MM:SS screenshot times ...]"""
import sys, os, json, time
from playwright.sync_api import sync_playwright
target, out, until = sys.argv[1:4]; shots = sorted(sys.argv[4:]); os.makedirs(out, exist_ok=True); url = target if '://' in target else 'file://' + os.path.abspath(target); hs = lambda: time.strftime('%H:%M:%S', time.gmtime(time.time() + 28800))
JS = '''()=>{var D=window.TXO_DEBUG,g=function(i){var e=document.getElementById(i);return e.hidden?"":e.textContent;},c=D.L.C||{};return {st:D.Feed.st.state,rate:D.Feed.rate(),total:D.Feed.st.total,mb:D.Feed.st.bytes/1048576,live:g("liveTxt"),name:g("txName"),px:g("txPx"),t:g("txT"),spot:g("spot"),vix:g("vix"),status:g("status"),note:g("stale"),warn:g("warn"),src:c.src,lvl:c.lvl,F0:c.M&&c.M.F0,s0:c.M&&c.M.s0,tq:c.M&&c.M.tq,both:c.rows?c.rows.filter(function(r){return r.c!=null&&r.p!=null;}).length:0,rows:document.querySelectorAll("#tqBody .cell").length,cost:D.cost(),plan:D.L.plan,chips:Array.from(document.querySelectorAll("#contractChips .chip")).map(function(b){return b.textContent;}).join(","),opened:D.Feed.st.opened,want:D.Feed.want().length};}'''
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'], proxy={'server': os.environ['HTTPS_PROXY']}); pg = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='zh-TW', timezone_id='Asia/Taipei').new_page(); pg.on('pageerror', lambda e: print(hs(), 'PAGEERROR', str(e)[:500], flush=True)); pg.on('console', lambda m: print(hs(), 'console', m.type, m.text[:400], flush=True) if m.type in ('error', 'warning') else None)
    pg.add_init_script('window.TXO_DEBUG=1'); pg.goto(url); last = None; n = 0; shutil = None
    while hs() < until:
        try: s = pg.evaluate(JS)
        except Exception as e: print(hs(), 'eval', str(e)[:200], flush=True); time.sleep(1); continue
        key = (s['st'], s['src'], s['name'], s['note'], s['rows'], s['plan'], s['chips'], s['opened'], s['warn'])
        if key != last or n % 40 == 0: print(hs(), json.dumps(s, ensure_ascii=False), flush=True); last = key
        n += 1
        if shots and hs() >= shots[0]: pg.screenshot(path=out + '/open_%s.png' % shots.pop(0).replace(':', '')); 
        if n == 10: pg.evaluate("document.getElementById('livePanel').open=true;document.getElementById('monPanel').open=true")
        time.sleep(.5)
    print('stats', pg.eval_on_selector('#stats', 'e=>e.textContent')); print('check', pg.eval_on_selector('#chkTable', 'e=>e.innerText')); pg.screenshot(path=out + '/open_final.png', full_page=True); b.close()
