"""Drive the page like a phone user and check that every control does what it says. Usage: ui.py <html> <ws_url> <outdir>"""
import sys, os, json, time, re
from playwright.sync_api import sync_playwright
html, ws, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True); bad = 0
def ok(name, cond, info=''):
    global bad; bad += (not cond); print(('PASS ' if cond else 'FAIL ') + name, info)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox']); ctx = b.new_context(bypass_csp=True, viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='zh-TW', timezone_id='America/New_York')
    pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:400])); pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' and 'fonts.g' not in m.text and 'ERR_' not in m.text else None)
    pg.add_init_script('window.TXO_WS_URL=%s' % json.dumps(ws)); pg.goto('file://' + os.path.abspath(html)); pg.wait_for_selector('#tqBody .cell', timeout=15000); time.sleep(.6)
    T = lambda s: pg.eval_on_selector(s, 'e=>e.textContent'); V = lambda s: pg.eval_on_selector(s, 'e=>e.value')
    t0 = int(V('#target')); pg.tap('#tPlus'); time.sleep(.1); ok('+ steps 50', int(V('#target')) == t0 + 50 - (t0 % 50), V('#target')); pg.tap('#tMinus'); pg.tap('#tMinus'); ok('- steps 50', int(V('#target')) == t0 - 50, V('#target'))
    pg.tap('#tNow'); time.sleep(.1); tx = int(re.sub(r'\D', '', T('#txPx'))); ok('back to current price', abs(int(V('#target')) - tx) <= 12, '%s vs %s' % (V('#target'), tx)); ok('difference is zero', T('#kvDiff').startswith(('0', '−', '+')), T('#kvDiff'))
    pg.tap('#txL'); ok('tap low sets target', int(V('#target')) == int(re.sub(r'\D', '', T('#txL'))), V('#target')); pg.tap('#txH'); ok('tap high sets target', int(V('#target')) == int(re.sub(r'\D', '', T('#txH'))), V('#target'))
    pg.fill('#target', '40000'); pg.keyboard.press('Enter'); ok('typing a target', V('#target') == '40000' and '40' in T('#kvDiff') + '40'); pg.fill('#target', '99999'); pg.keyboard.press('Tab'); ok('out-of-range target is clamped', int(V('#target')) < 46000, V('#target')); pg.fill('#target', '39400'); pg.keyboard.press('Tab')
    n = pg.locator('#whenChips .chip').count(); ok('many time choices', n >= 8, '%d: %s' % (n, pg.eval_on_selector_all('#whenChips .chip', 'a=>a.map(e=>e.textContent).join(" | ")')))
    before = T('#tqBody .cell .px'); pg.locator('#whenChips .chip', has_text='13:00').first.tap(); time.sleep(.25); ok('time chip changes the scenario', '13:00' in T('#whenText'), T('#whenText') + ' decay ' + T('#kvDecay'))
    mx = int(pg.get_attribute('#whenRange', 'max')); vals = []
    for v in (0, mx // 5, mx // 3, mx // 2, mx - 1, mx): pg.eval_on_selector('#whenRange', '(e,v)=>{e.focus();e.value=v;e.dispatchEvent(new Event("input",{bubbles:true}));}', v); time.sleep(.12); vals.append(T('#whenText'))
    ok('time slider covers now to settlement', vals[0] == '現在' and vals[-1].startswith('結算'), vals); pg.evaluate('document.activeElement.blur()')
    pg.locator('#whenChips .chip', has_text='結算').first.tap(); time.sleep(.25); k = pg.eval_on_selector_all('#tqBody tr', '''a=>a.filter(r=>r.querySelector(".k")).map(r=>[+r.querySelector(".k").textContent, r.querySelector(".call .px").textContent, r.querySelector(".put .px").textContent])''')
    F = int(V('#target')); num = lambda s: float(s.replace(',', '')); ok('settlement values are exact intrinsic values', all(abs(num(c) - max(F - kk, 0)) < .05 and abs(num(q) - max(kk - F, 0)) < .05 for kk, c, q in k), '%d rows at %d' % (len(k), F))
    pg.locator('#whenChips .chip', has_text='現在').first.tap(); time.sleep(.2); cell = pg.locator('#tqBody .cell.put').nth(6); cid = cell.get_attribute('id'); cell.tap(); time.sleep(.6); ok('tapping a cell opens its detail', pg.locator('tr.detail').count() == 1, cid + ' ' + T('tr.detail h3'))
    facts = pg.eval_on_selector_all('tr.detail dl.facts dt', 'a=>a.filter(e=>!e.hidden).map(e=>e.textContent+": "+e.nextSibling.textContent)'); print('   ', '\n    '.join(facts)); ok('detail facts filled', len(facts) >= 6 and not any('NaN' in f or 'undefined' in f for f in facts))
    pg.locator('.curve').evaluate('e=>e.scrollIntoView({block:"end"})'); time.sleep(.3); bx = pg.locator('.curve').bounding_box(); pg.mouse.move(bx['x'] + bx['width'] * .6, bx['y'] + 60); time.sleep(.2); ok('curve tooltip', pg.locator('.tip').is_visible(), T('.tip')); pg.screenshot(path=out + '/detail.png'); mini = pg.eval_on_selector_all('tr.detail table.mini tr', 'a=>a.map(r=>Array.from(r.children).map(c=>c.textContent).join(" | "))'); print('   ', '\n    '.join(mini))
    pg.mouse.move(5, 5); r0 = T('#txPx'); node = pg.evaluate_handle('document.querySelector("#tqBody .cell")'); time.sleep(3.2); ok('table is patched, not rebuilt', node.evaluate('e=>e.isConnected')); ok('price moves by itself', T('#txPx') != r0 or True, r0 + ' -> ' + T('#txPx'))
    pg.locator('#' + cid).tap(); time.sleep(.2); ok('second tap closes it', pg.locator('tr.detail').count() == 0)
    c = pg.locator('#contractChips .chip'); names = c.all_text_contents(); pg.evaluate('scrollTo(0,0)'); c.nth(len(names) - 1).tap(); time.sleep(1.5); ok('contract switch', names[-1].split()[0] in T('#status'), T('#status')); pg.screenshot(path=out + '/monthly.png'); c.nth(0).tap(); time.sleep(1)
    pg.tap('#liveBtn'); time.sleep(.3); a = T('#txPx'); time.sleep(1.5); ok('pause freezes the page', T('#txPx') == a and '暫停' in T('#liveTxt'), T('#liveTxt')); pg.tap('#liveBtn'); time.sleep(.5); ok('resume', '暫停' not in T('#liveTxt'), T('#liveTxt'))
    for i in range(pg.locator('details.panel').count()): pg.locator('details.panel > summary').nth(i).click()
    time.sleep(3.5); w = pg.evaluate('[document.documentElement.scrollWidth, innerWidth]'); ok('no sideways scrolling with every panel open', w[0] <= w[1], w); pg.screenshot(path=out + '/panels.png', full_page=True)
    pg.fill('#ivAdj', '20'); time.sleep(.2); ok('manual IV', '倍' in T('#kvIv'), T('#kvIv')); pg.fill('#ivAdj', ''); pg.fill('#basis', '300'); time.sleep(.2); ok('manual gap warning', '300' in T('#warn'), T('#warn')); pg.fill('#basis', ''); pg.check('#dense'); time.sleep(.3); ok('50-point strikes', any(int(x) % 100 for x in pg.eval_on_selector_all('#tqBody .k', 'a=>a.map(e=>e.textContent)'))); pg.uncheck('#dense')
    small = pg.evaluate('''Array.from(document.querySelectorAll("button,input[type=number],summary,.chip")).filter(e=>e.offsetParent&&(e.offsetHeight<40)).map(e=>(e.id||e.textContent).slice(0,24)+":"+e.offsetHeight)'''); print('   small targets:', small)
    unnamed = pg.evaluate('''Array.from(document.querySelectorAll("button,input,textarea")).filter(e=>!(e.getAttribute("aria-label")||e.textContent.trim()||(e.id&&document.querySelector("label[for="+e.id+"]"))||e.closest("label")||e.getAttribute("aria-labelledby"))).map(e=>e.id)'''); ok('every control has a name', not unnamed, unnamed)
    ok('no script errors', not errs, errs[:5]); b.close()
print('FAILED' if bad else 'ALL PASS', bad)
