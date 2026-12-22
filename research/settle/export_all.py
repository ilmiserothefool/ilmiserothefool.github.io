import sys; sys.path.insert(0,'/home/claude/settle'); import glob, json, numpy as np, pandas as pd, datetime as dt
FSP=json.load(open('/home/claude/settle/fsp.json')); ob=pd.read_pickle('/home/claude/data/bars_all/opt_bars.pkl'); TK=pd.read_pickle('/home/claude/data/bars_all/tx_ticks.pkl')
def exp_day(code):
    y,m=int(code[:4]),int(code[4:6]); f=dt.date(y,m,1); wd=4 if 'F' in code else 2; n=int(code[7]) if len(code)>6 else 3; x=f+dt.timedelta((wd-f.weekday())%7+7*(n-1)); return (x-dt.date(1970,1,1)).days
ob=ob[(ob['minute']%1440>=745)&(ob['minute']%1440<811)]; print(len(ob)); sec='lsec' if 'lsec' in ob.columns else None; print(ob.columns.tolist())
for f in sorted(glob.glob('/home/claude/settle/dl/tw_*.json')):
    d=f[-13:-5]; r=json.load(open(f))['data']; v=lambda x: float(x[1].replace(',','')); X=[v(x) for x in r if '13:00:00'<x[0]<='13:25:00']; P=[v(x) for x in r if '12:30:00'<x[0]<='13:00:00']; M=[v(x) for x in r if '09:30:00'<=x[0]<='13:00:00'][::12]
    day=(dt.date(int(d[:4]),int(d[4:6]),int(d[6:]))-dt.date(1970,1,1)).days*1440; t0=(day+780)*60; t=TK[(TK['tsec']>=t0-3600)&(TK['tsec']<t0+1860)]; code=FSP.get(d,[None,None]); ex=t.groupby('exp')['qty'].sum(); ex=ex[ex.index!=code[0]]; t=t[t['exp']==ex.idxmax()]
    tt=(t['tsec']-t0).to_numpy(); tp=t['price'].to_numpy(); g=np.arange(-1800,1801); tx=tp[np.clip(np.searchsorted(tt,g,side='right')-1,0,len(tp)-1)]; o=ob[(ob['minute']>=day+750)&(ob['minute']<day+811)].copy(); o['t']=(o['minute']-day-780)*60+o['lsec']; o=o[o['t']>=-1800].sort_values('t'); U={e:round((exp_day(e)*1440+810-day-780)/1440.,4) for e in o['exp'].unique()}
    json.dump(dict(d=d,code=code[0],fsp=code[1],X=[round(x,2) for x in X],pre=[round(x,2) for x in P],mins=M,close=v(r[-1]),t0=-1800,tx=[float(x) for x in tx],fut=ex.idxmax(),U=U,opt=[[e,float(k),1 if c.upper()=='C' else 0,int(tt_),float(p)] for e,k,c,tt_,p in zip(o['exp'],o['strike'],o['cp'],o['t'],o['last'])]),open('js/all/%s.json'%d,'w'),separators=(',',':'))
print('done')
