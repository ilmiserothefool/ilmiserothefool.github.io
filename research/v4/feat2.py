from base import *
P=pd.read_pickle('pairs.pkl'); S=pd.read_pickle('snaps.pkl')
# level now against the level at the last day-session close of the same series (what settlement prices tell every visitor)
S=S.sort_values(['sid','t']); S['devS']=np.nan
for sid,q in S.groupby('sid'):
    t=q['t'].to_numpy(); v=q['lv'].to_numpy(); m=t%1440; cl=(m>=795)&(m<=825); tc=t[cl]; vc=v[cl]
    for j,ix in enumerate(q.index):
        a=np.searchsorted(tc,t[j]-31)-1
        # last snapshot of the most recent earlier day session (13:15-13:45), before the current session began
        while a>=0 and (t[j]//1440==tc[a]//1440 and m[j]<=825): a-=1
        if a>=0 and t[j]-tc[a]<5*1440: S.loc[ix,'devS']=v[j]-vc[a]
S=S.sort_index(); S['nx']=np.nan
for t,q in S.groupby('t'):
    if len(q)>=2: o=q.sort_values('U'); S.loc[o.index[0],'nx']=o['lv'].iloc[0]-o['lv'].iloc[1]; S.loc[o.index[1:],'nx']=np.nan
P['devS']=S['devS'].to_numpy()[P['i0'].to_numpy()]; P['nx']=S['nx'].to_numpy()[P['i0'].to_numpy()]; P.to_pickle('pairs.pkl'); S.to_pickle('snaps.pkl')
days=np.array(sorted(P['fd0'].unique())); half=days[len(days)//2]; ok=(P['U1']>.3)&np.isfinite(P['res'])&(P['u'].abs()<4)
clip=lambda z: np.clip(z,*np.nanquantile(z,[.02,.98]))
for k in ['devS','nx','dev4h','dev1h']:
    r=[]
    for h in HS:
        q=P[ok&(P.h==h)&np.isfinite(P[k])]; a=q[q.fd0<half]; b=q[q.fd0>=half]; c=lambda z: (np.corrcoef(clip(z[k]),clip(z.res))[0,1],np.polyfit(clip(z[k]),clip(z.res),1)[0]) if len(z)>40 else (np.nan,np.nan); x,y=c(a),c(b); r.append('%+.2f/%+.2f (%+.2f/%+.2f)'%(x[0],y[0],x[1],y[1]))
    print('%-6s corr (slope), halves: '%k,'  '.join(r))
print('is the opening effect the same for every maturity? mean residual, h=60'); P['Ub']=pd.cut(P['U0'],[0,8,20,40,80,400])
for m in (525,540,555,570,585,600,900,915,930):
    print('%02d:%02d'%(m//60,m%60),'  '.join('%s %+.3f(n%d)'%(str(b),q.res.mean(),len(q)) for b,q in P[ok&(P.h==60)&(P.m0==m)].groupby('Ub',observed=True)),'  days positive %.0f%%'%(100*(P[ok&(P.h==60)&(P.m0==m)].groupby('fd0').res.mean()>0).mean()))
print('sd of dev4h',S.dev4h.std(),'devS',S.devS.std())
