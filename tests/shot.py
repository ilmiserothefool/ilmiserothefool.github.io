"""Open the built page in Chrome against a feed, then report state and take screenshots.
Usage: shot.py <html_or_url> <outdir> [ws_url|-] [wait_s] [device: phone|desktop|phone-dark]"""
import sys, os, json, time
from playwright.sync_api import sync_playwright
target, outdir = sys.argv[1:3]; ws = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != '-' else None; wait = float(sys.argv[4]) if len(sys.argv) > 4 else 8; dev = sys.argv[5] if len(sys.argv) > 5 else 'phone'
os.makedirs(outdir, exist_ok=True); url = target if '://' in target else 'file://' + os.path.abspath(target)
with sync_playwright() as p:
    px = os.environ.get('HTTPS_PROXY'); kw = dict(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    if px and not (ws and '127.0.0.1' in ws): kw['proxy'] = {'server': px}
    b = p.chromium.launch(**kw)
    ctx = b.new_context(bypass_csp=bool(ws and '127.0.0.1' in ws), viewport={'width': 390, 'height': 844} if dev.startswith('phone') else {'width': 1280, 'height': 900}, device_scale_factor=2 if dev.startswith('phone') else 1, is_mobile=dev.startswith('phone'), has_touch=dev.startswith('phone'), color_scheme='dark' if 'dark' in dev else 'light', locale='zh-TW', timezone_id='Asia/Taipei')
    pg = ctx.new_page(); logs = []; pg.on('console', lambda m: logs.append(m.type + ': ' + m.text)); pg.on('pageerror', lambda e: logs.append('PAGEERROR ' + str(e)[:600]))
    if ws: pg.add_init_script('window.TXO_WS_URL=%s' % json.dumps(ws))
    t0 = time.time(); pg.goto(url, wait_until='domcontentloaded')
    try: pg.wait_for_selector('#tqBody .cell', timeout=int(wait * 1000)); print('table after %.2f s' % (time.time() - t0))
    except Exception as e: print('no table within', wait, 's')
    time.sleep(min(wait, 3))
    pg.screenshot(path=outdir + '/%s_top.png' % dev); pg.screenshot(path=outdir + '/%s_full.png' % dev, full_page=True)
    if len(sys.argv) > 6: b.close(); sys.exit()
    ids = ['txName', 'txPx', 'txChg', 'liveTxt', 'txO', 'txH', 'txL', 'txT', 'spot', 'status', 'stale', 'targetLabel', 'tNow', 'whenText', 'kvDiff', 'kvSd', 'kvDecay', 'kvIv', 'kvPl', 'kvP', 'band', 'warn', 'empty', 'tsNote']
    print(json.dumps(pg.evaluate('(ids)=>{var o={};ids.forEach(function(i){var e=document.getElementById(i);o[i]=e?(e.hidden?"(hidden) ":"")+(e.value!==undefined&&e.tagName==="INPUT"?e.value:e.textContent):null;});o.chips=Array.from(document.querySelectorAll("#contractChips .chip")).map(function(b){return b.textContent+(b.getAttribute("aria-pressed")==="true"?"*":"");});o.rows=document.querySelectorAll("#tqBody tr").length;o.sw=[document.documentElement.scrollWidth,innerWidth];return o;}', ids), ensure_ascii=False, indent=1))
    print('console:', logs[:20]); b.close()
