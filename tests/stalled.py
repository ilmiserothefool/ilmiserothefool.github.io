"""What the page says when the server answers but its data stands still, and when it stops answering. Usage: stalled.py <html> <ws> <seconds>"""
import sys, os, json, time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox']); pg = b.new_context(bypass_csp=True, viewport={'width': 390, 'height': 844}).new_page(); pg.on('pageerror', lambda e: print('ERR', str(e)[:300])); pg.add_init_script('window.TXO_WS_URL=%s;window.TXO_DEBUG=1' % json.dumps(sys.argv[2])); pg.goto('file://' + os.path.abspath(sys.argv[1])); pg.wait_for_selector('#tqBody .cell', timeout=15000); t0 = time.time(); last = None
    while time.time() - t0 < float(sys.argv[3]):
        s = pg.evaluate('[document.getElementById("liveTxt").textContent,TXO_DEBUG.Feed.st.state,TXO_DEBUG.Fast.st.state,Math.round(TXO_DEBUG.Fast.rate()*10)/10,TXO_DEBUG.Feed.st.opened]')
        if s != last: print('%.1f' % (time.time() - t0), s); last = s
        time.sleep(.5)
    b.close()
