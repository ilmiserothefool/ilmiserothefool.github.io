"""Replay a real settlement day at speed and check the page's result: real index, real future, and the real last trades of every other series.
Usage: settle_sim.py <settle html> <twse json of the day> <twse json used as the previous day> <official price> <outdir> <trades json> [webkit]"""
import sys, os, json, time, asyncio, threading, math, random
import websockets
from playwright.sync_api import sync_playwright
html, day_f, prev_f, official, out, trades = sys.argv[1:7]; wk = len(sys.argv) > 7; os.makedirs(out, exist_ok=True); J = json.load(open(day_f)); DAY = J['date']; IX = [(sum(int(a) * b for a, b in zip(r[0].split(':'), (3600, 60, 1))), float(r[1].replace(',', ''))) for r in J['data']]; TAB = dict(IX); PORT = 8900 + random.randint(0, 90)
midnight = time.mktime(time.strptime(DAY, '%Y%m%d')) - time.timezone - 28800 if time.timezone else __import__('calendar').timegm(time.strptime(DAY, '%Y%m%d')) - 28800
class Sim: start = 0; speed = 20; real = 0; stall = None
def sim(): return Sim.start + (time.time() - Sim.real) * Sim.speed
lab = lambda s: '%02d%02d%02d' % (s // 3600, s % 3600 // 60, s % 60)
def erf_c(F, K, s): d = (F - K) / s; return (F - K) * .5 * (1 + math.erf(d / 2 ** .5)) + s * math.exp(-d * d / 2) / (2 * math.pi) ** .5
# real trades: (series) -> times and prices; quotes come from a smile fitted to them
import bisect; TR = json.load(open(trades)); T00 = 46800; OPT = {}; MONTH = 'ABCDEFGHIJKL'; PUTM = 'MNOPQRSTUVWX'; PRE = {'W1': 'TX1', 'W2': 'TX2', '': 'TXO', 'W4': 'TX4', 'W5': 'TX5', 'F1': 'TXU', 'F2': 'TXV', 'F3': 'TXX', 'F4': 'TXY', 'F5': 'TXZ'}
def pre_of(code): return PRE[code[6:]], int(code[4:6]) - 1, code[3]
for e, k, c, t, x in TR['opt']: OPT.setdefault((*pre_of(e), int(k), c), ([], []))[0].append(t); OPT[(*pre_of(e), int(k), c)][1].append(x)
def tx(t): a = TR['tx']; return a[int(min(max(t - T00 - TR['t0'], 0), len(a) - 1))]
def bs(F, K, s, c): d = math.log(F / K) / s + s / 2; N = lambda x: .5 * (1 + math.erf(x / 2 ** .5)); p = F * N(d) - K * N(d - s); return p if c else p - F + K
def smile(e):                                       # total volatility against strike distance, from trades of the hour moved with the future
    U = TR['U'][e]; s0 = .35 * (U / 365) ** .5; T = tx(T00 + 900); gap = 0; co = [s0, 0, 0]
    import numpy as np
    for _ in range(4):
        f = {}; pts = []
        for ee, k, c, t, x in TR['opt']:
            if ee != e: continue
            F = T + gap; u = math.log(k / F) / s0; s = min(max(co[0] + co[1] * u + co[2] * u * u, .4 * co[0]), 3 * co[0]); de = (bs(F + 5, k, s, c) - bs(F - 5, k, s, c)) / 10; pts.append((k, c, x + de * (T - tx(T00 + t)) * .97)); f.setdefault(k, {}).setdefault(c, []).append(pts[-1][2])
        lv = [k + np.median(v[1]) - np.median(v[0]) for k, v in f.items() if len(v) == 2 and abs(k / T - 1) < .05]; gap = float(np.median(lv)) - T if len(lv) >= 3 else gap; F = T + gap; xs = []; ys = []
        for k, c, x in pts:
            if (k >= F) != bool(c) or x <= 1 or abs(math.log(k / F)) > 3 * s0: continue
            lo, hi = 1e-4, 3.
            for _i in range(36): m = (lo + hi) / 2; lo, hi = (m, hi) if bs(F, k, m, c) < x else (lo, m)
            xs.append(math.log(k / F) / s0); ys.append(lo)
        A = np.vstack([np.ones(len(xs)), xs, np.square(xs)]).T; co = [float(v) for v in np.linalg.lstsq(A, np.array(ys), rcond=None)[0]]; s0 = co[0]
    return dict(gap=gap, s0=s0, co=co, exp=U)
EXPS = {}
for e in TR['U']:
    if e != TR['code'] and .5 < TR['U'][e] < 46 and sum(1 for o in TR['opt'] if o[0] == e) > 60: a, b, c_ = pre_of(e); EXPS[(a, b, c_)] = smile(e)
print('series served:', {k: (round(v['gap']), round(v['s0'], 4)) for k, v in EXPS.items()}, flush=True); D0 = __import__('datetime').date(int(DAY[:4]), int(DAY[4:6]), int(DAY[6:])); CACHE = {}
def real(sym, t):                                   # an option of another expiry: last real trade before t, quote from the smile at the current future
    a, k, l, y = sym[:3], int(sym[3:8]), sym[8], sym[9]; m = MONTH.find(l); c = 1; m, c = (m, 1) if m >= 0 else (PUTM.find(l), 0); z = EXPS.get((a, m, y))
    if not z: return None
    F = tx(t) + z['gap']; u = math.log(k / F) / z['s0']; s = min(max(z['co'][0] + z['co'][1] * u + z['co'][2] * u * u, .4 * z['s0']), 3 * z['s0']); p = bs(F, k, s, c); h = max(.1, min(.02 * p, 6)); ex = (D0 + __import__('datetime').timedelta(days=round(z['exp'] - .02))).strftime('%Y%m%d'); r = {'101': '%.1f' % max(p - h, .1), '102': '%.1f' % (p + h), '129': '100.0', '134': str(k), '144': DAY, '145': '0', '222': ex}; q = OPT.get((a, m, y, k, c))
    if q:
        i = bisect.bisect_left(q[0], t - T00) - 1
        if i >= 0: r.update({'125': '%.1f' % q[1][i], '143': lab(T00 + q[0][i]), '404': str(i + 1)})
    return r
def snap(sym):
    t = sim(); s = int(t // 5 * 5); s = min(max(s, 32400), 48600); S = TAB[s]
    if sym == 'TXF-S': return {'125': '%.2f' % S, '129': '36000.00', '143': lab(s), '144': DAY, '145': '0', '222': '0'}
    w = [v for k, v in IX if 46800 < k <= min(s, 48300)]; F = (sum(w) + (301 - len(w)) * S) / 301
    if sym in ('TXFL6-F', 'TXFA7-F'): p = F if sym == 'TXFL6-F' else tx(t); return {'125': '%.2f' % p, '101': '%.2f' % (p - 1), '102': '%.2f' % (p + 1), '129': '36000.00', '143': lab(int(t)), '144': DAY, '145': '0', '222': '20261216' if sym == 'TXFL6-F' else '20270120'}
    for pre, exp, c, p, sig in (('TXO', '20261216', 'L6', 'X6', 60),):
        if sym.startswith(pre) and sym.endswith('-O') and sym[8:10] in (c, p):
            K = int(sym[3:8]); C = erf_c(F, K, sig); x = max(C if sym[8:10] == c else C - F + K, .1) + random.uniform(-.4, .4); x = max(x, .2); return {'125': '%.1f' % x, '101': '%.1f' % max(x - .6, .1), '102': '%.1f' % (x + .6), '129': '100.0', '134': str(K), '143': lab(int(t)), '144': DAY, '145': '0', '222': exp, '404': '10'}
    if sym.endswith('-O'): return real(sym, t)
clients = {}
async def handler(ws):
    clients[ws] = []
    try:
        async for raw in ws:
            m = json.loads(raw); L = m.get('symbols', clients[ws]); clients[ws] = L
            if Sim.stall and Sim.stall[0] <= sim() < Sim.stall[1]: continue
            for s in L:
                v = snap(s)
                if v and s.endswith('-O'): v = {k: x for k, x in v.items() if k not in ('134', '222')}       # as the exchange has sent options since 2026-12-31
                if v: await ws.send(json.dumps({'type': 'quote', 'mode': 1, 'quote': {'symbol': s, 'values': v}}))
    except websockets.ConnectionClosed: pass
    finally: clients.pop(ws, None)
async def digest():
    while True:
        await asyncio.sleep(5 / Sim.speed)
        if Sim.stall and Sim.stall[0] <= sim() < Sim.stall[1]: continue
        for ws, L in list(clients.items()):
            for s in L:
                v = snap(s)
                if v and s != 'TXF-S':
                    try: await ws.send(json.dumps({'type': 'quote', 'mode': 0, 'quote': {'symbol': s, 'values': v}}))
                    except websockets.ConnectionClosed: break
def serve():
    async def main():
        async with websockets.serve(handler, '127.0.0.1', PORT): await digest()
    asyncio.run(main())
threading.Thread(target=serve, daemon=True).start(); time.sleep(.5); bad = 0
def ok(n, c, i=''):
    global bad; bad += not c; print(('PASS ' if c else 'FAIL ') + n, i, flush=True)
w = [v for k, v in IX if 46800 < k <= 48300]; true = (sum(w) + TAB[48600]) / 301; T = lambda h, m, s=0: h * 3600 + m * 60 + s
with sync_playwright() as p:
    b = p.webkit.launch() if wk else p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    def openpage(start, stop, shots, stall=None, pub=T(13, 50), storage=None):
        Sim.start, Sim.real, Sim.stall = start, time.time(), stall
        ctx = b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, bypass_csp=True, locale='zh-TW', timezone_id='Asia/Taipei', storage_state=storage) if False else b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, bypass_csp=True, locale='zh-TW', timezone_id='America/New_York'); pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:300]))
        def twse(route):
            d = route.request.url[-8:]; ready = d == DAY and sim() > pub
            body = open(day_f, encoding='utf-8').read() if ready else json.dumps({**json.load(open(prev_f)), 'date': d}) if d < DAY else '{"stat":"no data","total":0}'; route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=body)
        pg.route('https://www.twse.com.tw/**', twse); pg.route('https://fonts.*/**', lambda r: r.abort())
        pg.add_init_script('(function(){var R=Date,r0=R.now(),b=%f,s=%d;function now(){return b+(R.now()-r0)*s;}function D(){if(!(this instanceof D))return new R(now()).toString();return arguments.length?new (Function.prototype.bind.apply(R,[null].concat([].slice.call(arguments)))):new R(now());}D.now=now;D.UTC=R.UTC;D.parse=R.parse;D.prototype=R.prototype;window.Date=D;window.TXO_SPEED=s;window.TXO_GAP=60;window.TXO_DEBUG=1;window.TXO_WS_URL="ws://127.0.0.1:%d";})()' % ((midnight + sim()) * 1000, Sim.speed, PORT)); pg.goto(html if '://' in html else 'file://' + os.path.abspath(html)); g = {}
        for t in shots:
            while sim() < t: pg.wait_for_timeout(20)
            g[t] = pg.evaluate('''()=>{var o={};["ttl","sub","liveTxt","l1","b1","l2","b2","note","warn","t1","t2","t3","t4L","t4","r2","prevT","prevV"].forEach(function(i){var e=document.getElementById(i);o[i]=e.closest("[hidden]")?"":e.textContent;});o.need=document.getElementById("needBox").hidden?0:Array.from(document.querySelectorAll("#needBody tr")).map(function(r){return Array.from(r.children).map(function(c){return c.textContent;}).join(" | ");});o.sw=document.documentElement.scrollWidth;return o;}'''); pg.screenshot(path=out + '/%s_%s.png' % (lab(int(start)), lab(int(t))), full_page=True)
        ctx.close(); return g, errs
    num = lambda s: float(s.replace(',', '').replace('約 ', '')) if s and s != '—' else float('nan')
    def upto(t): x = [v for k, v in IX if 46800 < k <= t]; return sum(x) / len(x)
    def show(g):
        for t, v in g.items(): print('   ', lab(int(t)), {k: x for k, x in v.items() if x and k != 'sw'})
    g, e = openpage(T(12, 58), 0, [T(12, 59, 30), T(13, 5, 2), T(13, 14, 2), T(13, 24, 2), T(13, 27), T(13, 31), T(13, 56)]); show(g); k = list(g.values())
    ok('running mean at 13:14', abs(num(k[2]['b1']) - upto(T(13, 14))) < 1.5, (k[2]['b1'], round(upto(T(13, 14)), 2))); ok('exact at 13:27', abs(num(k[4]['b1']) - upto(T(13, 25))) < .011, (k[4]['b1'], round(upto(T(13, 25)), 2))); ok('final equals official', num(k[5]['b2']) == float(official) and abs(num(k[5]['b1']) - true) < .011, (k[5]['b1'], k[5]['b2'], official)); ok('official file replaces it', '證交所' in k[6]['note'] and num(k[6]['b2']) == float(official), k[6]['note']); ok('no gaps, no warning', not any(v['warn'] for v in k), [v['warn'] for v in k if v['warn']]); ok('no sideways scrolling', all(v['sw'] <= 393 for v in k)); ok('no script errors', not e, e[:3])
    print('--- opened at 13:12'); g, e = openpage(T(13, 12), 0, [T(13, 13), T(13, 20), T(13, 31), T(13, 56)]); i13 = upto(T(13, 13)); ok('late: usable within a minute', abs(num(list(g.values())[0]['b1']) - i13) < 25 and '八成' in list(g.values())[0]['warn'], (list(g.values())[0]['b1'], round(i13, 1), list(g.values())[0]['warn'])); ok('range shown', '～' in list(g.values())[0]['r2'], list(g.values())[0]['r2']); show(g); k = list(g.values()); ok('late: says what is missing', '沒收到' in k[1]['warn'], k[1]['warn']); i20 = upto(T(13, 20)); ok('late: missing part recovered', abs(num(k[1]['b1']) - i20) < 6 and k[1]['b1'].startswith('約'), (k[1]['b1'], round(i20, 1))); w20 = [v for t_, v in IX if 46800 < t_ <= T(13, 20)]; pj = (sum(w20) + (301 - len(w20)) * TAB[T(13, 20)]) / 301; ok('late: projection', abs(num(k[1]['b2']) - pj) < 6, (k[1]['b2'], round(pj, 1))); ok('late: need table shown', bool(k[1]['need'])); ok('late: final before the official file', abs(num(k[2]['b2']) - float(official)) <= 5, k[2]['b2']); ok('late: repaired by the official file', num(k[3]['b2']) == float(official) and not k[3]['warn'], k[3]['b2']); ok('no script errors', not e, e[:3])
    print('--- server silent 13:08-13:10'); g, e = openpage(T(12, 59, 30), 0, [T(13, 9, 40), T(13, 12), T(13, 31)], stall=(T(13, 8), T(13, 10))); show(g); k = list(g.values()); ok('gap is filled and declared', '用前後兩筆補' in k[2]['warn'] and abs(num(k[2]['b1']) - true) < 3, (k[2]['warn'], k[2]['b1'], round(true, 2))); ok('no script errors', not e, e[:3])
    print('--- looked at 13:02, away, back at 13:16'); g, e = openpage(T(13, 1), 0, [T(13, 2, 30), T(13, 18), T(13, 31)], stall=(T(13, 3), T(13, 16))); show(g); k = list(g.values()); i18 = upto(T(13, 18)); ok('two visits: hole recovered within the stated range', abs(num(k[1]['b1']) - i18) < 1.6 * float(k[1]['warn'].split('平均差在 ')[1].split(' ')[0]), (k[1]['b1'], round(i18, 1), k[1]['warn'])); ok('two visits: final', abs(num(k[2]['b2']) - float(official)) <= 5, k[2]['b2']); ok('no script errors', not e, e[:3])
    print('--- opened in the evening'); g, e = openpage(T(18, 0), 0, [T(18, 2)]); show(g); k = list(g.values()); ok('evening: filled in from the official file', num(k[0]['b2']) == float(official), k[0]['b2']); ok('no script errors', not e, e[:3]); b.close()
print('FAILED %d' % bad if bad else 'ALL PASS'); os._exit(1 if bad else 0)
