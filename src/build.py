"""Assemble txo/index.html from src/. Usage: build.py <src_dir> <facts.json> <out.html>"""
import sys, json, re, os
src, facts, out = sys.argv[1:4]; rd = lambda f: open(os.path.join(src, f), encoding='utf-8').read()
F = json.load(open(facts, encoding='utf-8')); par = json.load(open(os.path.join(src, 'params.json')))
body = rd('body.html').replace('@@PANELS@@', rd('panels.html'))
for k, v in F['tokens'].items():
    assert '@@%s@@' % k in body, k
    body = body.replace('@@%s@@' % k, v)
left = re.findall(r'@@\w+@@', body); assert not left, left
head = '''<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<title>台指選即時試算</title>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; manifest-src 'self'; connect-src wss://mis.taifex.com.tw; base-uri 'none'; form-action 'none'">
<meta name="description" content="台指期到某個價位時，各履約價選擇權大概值多少。行情由瀏覽器直接向期交所行情資訊網取得。">
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#f3f5f8">
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#0d1015">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="台指選">
<link rel="apple-touch-icon" href="icon-180.png">
<link rel="icon" type="image/png" href="icon-180.png">
<link rel="manifest" href="manifest.webmanifest">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap" media="print" onload="this.media='all'">
<style>
'''
js = "(function(){\n'use strict';\nvar P=" + json.dumps(par['P'], separators=(',', ':')) + ", CLOCK=" + json.dumps(par['CLOCK'], separators=(',', ':')) + ", FACTS=" + json.dumps(F['tables'], ensure_ascii=False, separators=(',', ':')) + ";\n" + rd('core.js') + rd('feed.js') + rd('app.js') + "})();\n"
assert '</script' not in js
html = head + rd('app.css') + '</style>\n</head>\n<body>\n' + body + '\n<script>\n' + js + '</script>\n</body>\n</html>\n'
open(out, 'w', encoding='utf-8').write(html); print('built', out, len(html.encode('utf-8')), 'bytes')
