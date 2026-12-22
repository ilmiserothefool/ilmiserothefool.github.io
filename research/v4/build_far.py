"""Tick files -> one-minute bars (v3: adds vwap/qty, MTX weekly futures and weekly/monthly spreads).
Usage: build3.py <opt_zip_dir> <fut_zip_dir> <out_dir>"""
import sys, os, zipfile, calendar, datetime as dt, time
import numpy as np, pandas as pd
opt_dir, fut_dir, out = sys.argv[1:4]

def rule_expiry(code):
    y, m = int(code[:4]), int(code[4:6]); tail = code[6:]
    wd, n = (2, 3) if tail == '' else ((2, int(tail[1])) if tail[0] == 'W' else (4, int(tail[1])))
    days = [d for d in range(1, calendar.monthrange(y, m)[1] + 1) if dt.date(y, m, d).weekday() == wd]
    return dt.date(y, m, days[n - 1]) if n <= len(days) else None

def minute_of(date_s, time_s):
    d = pd.to_datetime(date_s, format='%Y%m%d')
    day = ((d - pd.Timestamp('1970-01-01')) // pd.Timedelta(days=1)).astype('int64')
    t = time_s.astype('int64')
    return day * 1440 + (t // 10000) * 60 + (t // 100) % 100, t % 100

ob, fb, mb, sb, t0 = [], [], [], [], time.time()
for fn in sorted(os.listdir(opt_dir)):
    fdate = dt.datetime.strptime(fn[13:23], '%Y_%m_%d').date()
    z = zipfile.ZipFile(os.path.join(opt_dir, fn))
    o = pd.read_csv(z.open(z.infolist()[0]), encoding='cp950', skiprows=[1], header=0, dtype=str, skipinitialspace=True,
                    names=['date', 'prod', 'strike', 'exp', 'cp', 'time', 'price', 'qty', 'auc'], index_col=False)
    o = o[o['prod'].str.strip() == 'TXO'].copy()
    for c in ['date', 'strike', 'exp', 'cp', 'time', 'price', 'qty']: o[c] = o[c].str.strip()
    keep = []
    for code in o['exp'].unique():
        if '/' in code: continue
        e = rule_expiry(code)
        if e is not None and 10 <= (e - fdate).days <= 45 and len(code) == 6: keep.append(code)
    o = o[o['exp'].isin(keep)]
    o['minute'], o['sec'] = minute_of(o['date'], o['time'])
    o['strike'] = o['strike'].astype(float).astype(int); o['price'] = o['price'].astype(float); o['qty'] = o['qty'].astype(float)
    o['pq'] = o['price'] * o['qty']
    o = o.sort_values(['minute', 'sec'], kind='mergesort')
    g = o.groupby(['exp', 'strike', 'cp', 'minute'], sort=False).agg(last=('price', 'last'), count=('price', 'size'), qty=('qty', 'sum'), pq=('pq', 'sum'), lsec=('sec', 'last')).reset_index()
    g['vwap'] = g['pq'] / g['qty']; g = g.drop(columns='pq'); g['fdate'] = fdate.toordinal(); ob.append(g)
    print(fdate, len(g), keep, '[%.0fs]' % (time.time() - t0), flush=True)
ob = pd.concat(ob, ignore_index=True); ob.to_pickle(os.path.join(out, 'opt_far.pkl')); print('TOTAL', len(ob))
