import sys; sys.path.insert(0,'/home/claude/settle'); import glob, json, numpy as np, pandas as pd, datetime as dt
SD=pd.read_pickle('/home/claude/settle/sday.pkl'); FSP=json.load(open('/home/claude/settle/fsp.json')); out={}
for d,(code,f) in FSP.items():
    J=json.load(open('/home/claude/settle/js/all/%s.json'%d)); X=np.array(J['X']); day=(dt.date(int(d[:4]),int(d[4:6]),int(d[6:]))-dt.date(1970,1,1)).days*1440; o=SD[(SD['d']==d)&(SD['exp']==code)]; r={}
    for m in range(1,26):
        q=o[o['minute']==day+780+m-1].copy(); 
        if not len(q): continue
        q['cp']=q['cp'].str.upper(); p=q.pivot_table(index='strike',columns='cp',values='vwap'); w=q.pivot_table(index='strike',columns='cp',values='qty'); S=X[(m-1)*12:m*12].mean()
        if {'C','P'}<=set(p.columns):
            z=p.dropna(); z=z[np.abs(z.index-S)<=300]
            if len(z)>=3: r[m]=round(float(np.median(z.index+z['C']-z['P'])),2)
    out[d]=r
json.dump(out,open('/home/claude/settle/js/vwpar.json','w'))
M=np.full((len(out),26),np.nan); FU=M.copy()
for i,d in enumerate(sorted(out)):
    J=json.load(open('/home/claude/settle/js/all/%s.json'%d)); X=np.array(J['X']); fin=X.sum()+J['close']; tx=np.array(J['tx']); T=lambda t: tx[(np.asarray(t)+1800).astype(int)]
    for m in range(1,26):
        if m not in out[d]: continue
        n=int((m-.5)*12); L=301-n; b=(X-T(np.arange(5,1501,5))); fair=T(np.arange((m-1)*60,m*60)).mean()+b[max(0,n-18):n+6].mean(); M[i,m]=(301*out[d][m]-X[:n].sum())/L-fair; FU[i,m]=(fin-X[:n].sum())/L-fair
print('drift the options price in, against the fair index now: mean %.1f sd %.1f'%(np.nanmean(M[:,1:18]),np.nanstd(M[:,1:18]))); print('by minute sd',np.round(np.nanstd(M[:,1:24],axis=0),0)); print('day means',np.round(np.nanmean(M[:,1:18],axis=1),0),'within-day sd',np.round(np.nanstd(M[:,1:18],axis=1),0))
a=M-np.nanmean(M[:,1:18])
for k in (1,2,3,5,8,12): x=a[:,1:20-k].ravel(); y=a[:,1+k:20].ravel(); o=~np.isnan(x)&~np.isnan(y); print('lag',k,'corr %.2f'%np.corrcoef(x[o],y[o])[0,1],end='  ')
x=M[:,1:20].ravel(); y=FU[:,1:20].ravel(); o=~np.isnan(x)&~np.isnan(y); xc=np.clip(x[o],-60,60); print('\ndoes it come true? slope %.2f corr %.2f n %d'%((xc*y[o]).sum()/(xc*xc).sum(),np.corrcoef(xc,y[o])[0,1],o.sum()))
