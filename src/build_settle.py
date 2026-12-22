"""Assemble settle/index.html. Usage: build_settle.py <src_dir> <out.html>"""
import sys, json, os
src, out = sys.argv[1:3]; rd = lambda f: open(os.path.join(src, f), encoding='utf-8').read(); par = json.load(open(os.path.join(src, 'params.json')))
b = rd('build.py'); i = b.index("head = '''") + 10; head = b[i:b.index("'''", i)]
for a, c in (('<title>台指選即時試算</title>', '<title>台指選結算價即時平均</title>'), ('content="台指期到某個價位時，各履約價選擇權大概值多少。行情由瀏覽器直接向期交所行情資訊網取得。"', 'content="加權指數 13:00 到收盤的平均，也就是台指期和台指選的最後結算價，即時計算。"'), ('content="台指選"', 'content="結算平均"'), ('connect-src wss://mis.taifex.com.tw;', 'connect-src wss://mis.taifex.com.tw https://www.twse.com.tw;'), ('href="icon-180.png">\n<link rel="icon" type="image/png" href="icon-180.png">\n<link rel="manifest" href="manifest.webmanifest">', 'href="../txo/icon-180.png">\n<link rel="icon" type="image/png" href="../txo/icon-180.png">')):
    assert head.count(a) == 1, a; head = head.replace(a, c)
js = "(function(){\n'use strict';\nvar P=" + json.dumps(par['P'], separators=(',', ':')) + ", CLOCK=" + json.dumps(par['CLOCK'], separators=(',', ':')) + ", PROOF=" + rd('proof.json') + ";\n" + rd('core.js') + rd('path.js') + rd('feed.js') + rd('settle.js') + "})();\n"
assert '</script' not in js
html = head + rd('app.css') + rd('settle.css') + '</style>\n</head>\n<body>\n' + rd('settle_body.html') + '\n<script>\n' + js + '</script>\n</body>\n</html>\n'
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); open(out, 'w', encoding='utf-8').write(html); print('built', out, len(html.encode()), 'bytes')
