"""Open the settlement page late against the real feed, with the window moved to T0 minutes after midnight, and compare the recovered
average with a recording of the index. Usage: rehearse.py <html or url> <T0 min> <record.jsonl> <outdir> <open minutes after T0, comma list> [webkit]"""
import sys, json, time, os
from playwright.sync_api import sync_playwright
html, T0, rec, out, opens = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], [float(x) for x in sys.argv[5].split(',')]; wk = len(sys.argv) > 6; os.makedirs(out, exist_ok=True)
day = int((time.time() + 28800) // 86400) * 86400; now = lambda: time.time() + 28800 - day - T0 * 60
def truth():
    d = {}
    for line in open(rec):
        try: t, m = json.loads(line)
        except Exception: continue
        q = (m or {}).get('quote') or {}; v = q.get('values') or {}
        if q.get('symbol') == 'TXF-S' and '125' in v:
            lab = v.get('143') or last; last = lab; s = int(lab[:2]) * 3600 + int(lab[2:4]) * 60 + int(lab[4:]) - T0 * 60; d[s] = float(v['125'])
        elif q.get('symbol') == 'TXF-S' and '143' in v: last = v['143']
    return d
with sync_playwright() as p:
    b = p.webkit.launch() if wk else p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox']); pages = []
    for o in opens:
        while now() < o * 60: time.sleep(.2)
        ctx = b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, locale='zh-TW'); pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e, errs=errs: errs.append(str(e)[:200])); pg.add_init_script('window.TXO_DEBUG=1;window.TXO_T0=%d;' % T0); pg.goto(html if '://' in html else 'file://' + os.path.abspath(html)); st = time.time()
        for w in (8, 30, 60, 150):
            while time.time() - st < w: pg.wait_for_timeout(200)
            r = pg.evaluate('''()=>{var G=TXO_DEBUG,L=G.L,D=L.D,n=G.steps();var z={n:n,b1:document.getElementById("b1").textContent,b2:document.getElementById("b2").textContent,warn:document.getElementById("warn").textContent,H:L.H&&L.H.v,sd:L.H&&L.H.sd,used:L.H&&L.H.used,un:D.s.slice(0,n).findIndex(function(x){return x!=null;}),pr:D.q?D.q.p.length:0,z:D.q?D.q.z:null,iv:D.q&&D.q.iv,stage:L.stage,scan:L.scan?L.scan.length:0};return z;}''')
            t = truth(); u = r['un']; miss = [k for k in range(5, 5 * u + 1, 5) if k not in t]; x = [t[k] for k in range(5, 5 * u + 1, 5) if k in t]; m = sum(x) / max(len(x), 1)
            print('opened +%.1f min, after %ds: unseen %d, true mean %.1f, recovered %s sd %s, error %s pts of the settlement price; prints %d used %s, expiries %d; page: %s / %s; missing in record %d' % (o, w, u, m, r['H'] and round(r['H'], 1), r['sd'] and round(r['sd'], 1), r['H'] and round((r['H'] - m) * u / 301, 1), r['pr'], r['used'], len(r['z'] or []), r['b1'], r['b2'], len(miss)), flush=True)
        print('   ', r['warn'], errs[:2], 'iv', r['iv'], [(z['F0'], z['s0'], z['U']) for z in r['z'] or []], flush=True); pg.screenshot(path=out + '/open_%g.png' % o, full_page=True); ctx.close()
    b.close()
