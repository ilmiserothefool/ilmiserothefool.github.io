"""Numbers for the static panels, from the research outputs. Usage: facts.py <bars_dir> <speed_text_file> <out facts.json>"""
import sys, json, pandas as pd, html
B, sp, out = sys.argv[1:4]; o = json.load(open(B + '/oos.json')); lam = json.load(open(B + '/lam4.json')); par = json.load(open(B + '/final3.json'))['par']
tk = pd.read_pickle(B + '/tx_ticks.pkl'); import datetime as dt
a = (dt.datetime(2026, 11, 11, 15) - dt.datetime(1970, 1, 1)).total_seconds(); t = tk[tk['tsec'] >= a]; big = t[t['qty'] > 0]; fr = big[big['exp'].isin(['202611', '202612', '202701'])]
hl = [(15, '15 分鐘'), (30, '30 分鐘'), (60, '1 小時'), (120, '2 小時'), (240, '4 小時'), (480, '8 小時'), (960, '16 小時'), (1440, '24 小時'), (2880, '48 小時')]
rows = [[n, '%.1f 點' % o['near_h%d' % h]['v3_mae'], '%.0f%%' % o['wing_h%d' % h]['v3_rel'], '%.0f%%' % (100 * lam['oos']['h=%d' % h])] for h, n in hl]
rows.append(['全部', '%.1f 點' % o['near']['v3_mae'], '%.0f%%' % o['wing']['v3_rel'], '%.0f%%' % (100 * lam['oos']['all'])])
src = [('https://mis.taifex.com.tw/futures/', '期交所行情資訊網', '。即時行情。它的聲明規定：未經期交所書面同意，不得把行情公開播送、轉接或散布給別人。'),
       ('https://www.taifex.com.tw/cht/3/dlOptPrevious30DaysSalesData', '期交所：前 30 個交易日選擇權每筆成交資料', '；<a href="https://www.taifex.com.tw/cht/3/dlFutPrevious30DaysSalesData" target="_blank" rel="noopener">期貨每筆成交資料</a>。回測用，2026/9/23 到 12/22。'),
       ('https://www.taifex.com.tw/cht/2/tXO', '期交所：臺指選擇權契約規格', '。最後結算價是到期日收盤前 30 分鐘內指數的算術平均。'),
       ('https://www.taifex.com.tw/cht/4/calendar', '期交所：期貨市場行事曆', '。2026 和 2027 年的休市日。'),
       ('https://ideas.repec.org/a/eee/empfin/v4y1997i2-3p115-158.html', 'Andersen &amp; Bollerslev (1997)', '。日內波動的固定型態，變異數時鐘的依據。'),
       ('https://www.risk.net/derivatives/equity-derivatives/1564129/smile-dynamics-iv', 'Bergomi (2009)', '。指數移動後價平 IV 怎麼跟，偏斜黏性比率。'),
       ('https://arxiv.org/abs/1501.06980', 'Fukasawa (2017)', '。越接近到期價平偏斜越陡，支持以標準差為座標保持微笑形狀。'),
       ('https://www.nber.org/papers/w5500', 'Dumas, Fleming &amp; Whaley (1998)', '。把隱含波動率沿履約價平滑的簡單做法，預測表現不輸複雜模型。'),
       ('https://arxiv.org/abs/2107.07511', 'Angelopoulos &amp; Bates (2021)', '。用歷史誤差校準預測區間的方法。')]
tok = dict(speed=open(sp, encoding='utf-8').read().strip(), oosDays='29', oosRange='11/12 到 12/22', oosLo='{:,.0f}'.format(fr['price'].min()), oosHi='{:,.0f}'.format(fr['price'].max()), oosObs='%.0f 萬' % (o['all']['n'] / 1e4),
           calDays=str(lam['days_cal']), judDays=str(lam['days_oos']), nearMae='%.1f' % o['near']['v3_mae'], wingRel='%.0f' % o['wing']['v3_rel'], frozenCov='%.0f' % o['all']['cov'], wfMae='%.1f' % o['near']['wf_mae'],
           bf100='%.0f' % (100 * par['bf']), tteRel='%.0f' % o['tte0.5']['v3_rel'], sources='\n'.join('        <li><a href="%s" target="_blank" rel="noopener">%s</a>%s</li>' % s for s in src))
json.dump(dict(tokens=tok, tables=dict(oosHead=['多久以後', '價平附近', '價外', '區間涵蓋率'], oos=rows)), open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print({k: v for k, v in tok.items() if k != 'sources'}); print(rows)
