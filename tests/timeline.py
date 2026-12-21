"""Phases of the first load on the real feed: when frames are sent and received. Usage: timeline.py <html>"""
import sys, os, json, time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'], proxy={'server': os.environ['HTTPS_PROXY']}); ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='zh-TW')
    for trip in ('cold', 'warm'):
        pg = ctx.new_page(); ev = []; t0 = [0]
        def onws(ws):
            ev.append((time.time() - t0[0], 'ws created')); ws.on('framesent', lambda d: ev.append((time.time() - t0[0], 'sent %d symbols' % len(json.loads(d)['symbols'])))); ws.on('framereceived', lambda d: ev.append((time.time() - t0[0], 'recv', len(d))))
        pg.add_init_script('window.TXO_DEBUG=1'); pg.on('websocket', onws); t0[0] = time.time(); pg.goto('file://' + os.path.abspath(sys.argv[1])); ev.append((time.time() - t0[0], 'goto done')); pg.wait_for_selector('#tqBody .cell', timeout=20000); ev.append((time.time() - t0[0], 'TABLE')); time.sleep(1.5); print('average cost of a full pass %.1f ms' % pg.evaluate('TXO_DEBUG.cost()'))
        print('---', trip); n = 0; last = None; size = 0
        for e in sorted(ev, key=lambda x: x[0]):
            if e[1] == 'recv':
                n += 1; size += e[2]; first = e[0] if n == 1 else first; last = e[0]; continue
            if n: print('   %.2f-%.2f s  received %d messages, %.0f KB of text' % (first, last, n, size / 1024)); n = 0; size = 0
            print('   %.2f s  %s' % e[:2])
        if n: print('   %.2f-%.2f s  received %d messages, %.0f KB of text' % (first, last, n, size / 1024))
        pg.close()
    b.close()
