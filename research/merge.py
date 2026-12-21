"""Merge two batches of bars. Usage: merge.py <old_dir> <new_dir> <out_dir>"""
import pandas as pd, datetime as dt, sys
A, B, O = [x.rstrip('/') + '/' for x in sys.argv[1:4]]
cut=dt.date(2026,11,11).toordinal()
for f in ('opt_bars.pkl','mtx_bars.pkl','mtx_spread.pkl'):
    a=pd.read_pickle(A+f); b=pd.read_pickle(B+f); a=a[a['fdate']<cut]; c=pd.concat([a,b],ignore_index=True)
    for col in ('exp','cp'):
        if col in c: c[col]=c[col].astype(object).astype(str)
    c.to_pickle(O+f); print(f,len(a),len(b),len(c), 'fdates', c['fdate'].nunique())
a=pd.read_pickle(A+'tx_ticks.pkl'); b=pd.read_pickle(B+'tx_ticks.pkl')
c=pd.concat([a,b],ignore_index=True); c['exp']=c['exp'].astype(str); c=c.sort_values(['exp','tsec'],kind='mergesort').drop_duplicates(['exp','tsec'],keep='last').reset_index(drop=True); c.to_pickle(O+'tx_ticks.pkl'); print('ticks',len(a),len(b),len(c)); print(c.groupby('exp').agg(n=('price','size'),first=('tsec','min'),last=('tsec','max'),lo=('price','min'),hi=('price','max')).to_string())
