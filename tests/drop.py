"""The page must survive dropped connections. Usage: drop.py <html> <ws> (run against replay.py --drop N)"""
import sys, os, json, time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox']); pg = b.new_context(bypass_csp=True, viewport={'width': 390, 'height': 844}).new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:300]))
    pg.add_init_script('window.TXO_WS_URL=%s;window.TXO_DEBUG=1' % json.dumps(sys.argv[2])); pg.goto('file://' + os.path.abspath(sys.argv[1])); pg.wait_for_selector('#tqBody .cell', timeout=15000); seen = set(); t0 = time.time(); states = []
    while time.time() - t0 < 30:
        s = pg.evaluate('[TXO_DEBUG.Feed.st.state,document.getElementById("liveTxt").textContent,TXO_DEBUG.Feed.st.opened,document.querySelectorAll("#tqBody .cell").length]')
        if not states or states[-1][1][0] != s[0]: states.append((round(time.time() - t0, 1), s)); 
        time.sleep(.1)
    for s in states: print(s)
    print('errors', errs, '| table present throughout:', all(s[1][3] > 0 for s in states)); b.close()
