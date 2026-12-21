"""TX (all single-month contracts) second-level last prices. Usage: build_txticks.py <fut_zip_dir> <out_pkl>"""
import sys, os, zipfile, datetime as dt, numpy as np, pandas as pd
fut_dir, out = sys.argv[1:3]; rows = []
for fn in sorted(os.listdir(fut_dir)):
    z = zipfile.ZipFile(os.path.join(fut_dir, fn))
    f = pd.read_csv(z.open(z.infolist()[0]), encoding='cp950', header=0, dtype=str, names=['date', 'prod', 'exp', 'time', 'price', 'qty', 'near', 'far', 'auc'], index_col=False)
    for c in ['date', 'prod', 'exp', 'time', 'price', 'qty']: f[c] = f[c].str.strip()
    f = f[(f['prod'] == 'TX') & ~f['exp'].str.contains('/')].copy()
    d = pd.to_datetime(f['date'], format='%Y%m%d'); day = ((d - pd.Timestamp('1970-01-01')) // pd.Timedelta(days=1)).astype('int64')
    t = f['time'].astype('int64'); f['tsec'] = day * 86400 + (t // 10000) * 3600 + ((t // 100) % 100) * 60 + t % 100
    f['price'] = f['price'].astype(float); f['qty'] = f['qty'].astype(float)
    top = f['exp'].value_counts().index[:2]; f = f[f['exp'].isin(top)]
    f = f.sort_values(['exp', 'tsec'], kind='mergesort')
    g = f.groupby(['exp', 'tsec'], sort=False).agg(price=('price', 'last'), qty=('qty', 'sum')).reset_index(); rows.append(g)
r = pd.concat(rows, ignore_index=True).sort_values(['exp', 'tsec'], kind='mergesort').drop_duplicates(['exp', 'tsec'], keep='last')
r.to_pickle(out); print(r.groupby('exp').agg(n=('price', 'size'), first=('tsec', 'min'), last=('tsec', 'max')).to_string())
