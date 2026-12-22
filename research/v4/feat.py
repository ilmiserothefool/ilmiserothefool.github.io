from base import *
prof,ck,par=wf3.fit(None)
def frame(P=P,ck=ck,par=par):
    U0=ck.remaining(P['t0'].to_numpy(),P['exp'].to_numpy()); U1=ck.remaining(P['t1'].to_numpy(),P['exp'].to_numpy()); u=np.clip(P['u'].to_numpy(),-3,3); br=P['br10'].to_numpy()
    res=np.log(P['s01']/P['s00']).to_numpy()-.5*np.log(U1/U0)-((par['g1']+par['gb']*br)*u+par['g2']*u*u); return U0,U1,res
U0,U1,res=frame(); P['U0']=U0; P['U1']=U1; P['res']=res
# state per snapshot
Us=ck.remaining(S['t'].to_numpy(),S['exp'].to_numpy()); S['U']=Us; S['lv']=np.log(S['s0']/np.sqrt(np.maximum(Us,1e-6))); S['mod']=S['t']%1440
g=S.sort_values(['sid','t'])
def trail(n,mn):  # mean level of the same series over the last n minutes, excluding now
    out=np.full(len(S),np.nan)
    for sid,q in g.groupby('sid'):
        t=q['t'].to_numpy(); v=q['lv'].to_numpy(); ix=q.index.to_numpy()
        for j in range(len(t)):
            a=np.searchsorted(t,t[j]-n); 
            if j-a>=mn: out[ix[j]]=v[j]-v[a:j].mean()
    return out
S['dev1h']=trail(60,2); S['dev4h']=trail(240,4); S['dev1d']=trail(1440,8); S['dev3d']=trail(3*1440,20)
# cross-expiry: level against the others at the same minute (interpolated in log U)
S['term']=np.nan; S['nx']=np.nan
for t,q in S.groupby('t'):
    if len(q)<3: continue
    x=np.log(q['U'].to_numpy()); v=q['lv'].to_numpy(); o=np.argsort(x); x,v,ix=x[o],v[o],q.index.to_numpy()[o]
    for j in range(len(x)):
        m=np.arange(len(x))!=j; 
        if 0<j<len(x)-1: S.loc[ix[j],'term']=v[j]-np.interp(x[j],x[m],v[m])
        if j==0: S.loc[ix[j],'nx']=v[j]-v[1]
# recent moves of the future in units of its own expected move
txr=S.drop_duplicates('t').set_index('t')['txr'].sort_index(); T=txr.index.to_numpy(); X=np.log(txr.to_numpy())
def past(n):
    out=np.full(len(S),np.nan); a=np.searchsorted(T,S['t'].to_numpy()-n); b=np.searchsorted(T,S['t'].to_numpy()); ok=(a<len(T))&(T[np.minimum(a,len(T)-1)]>=S['t'].to_numpy()-n-20)&(b>a); out[ok]=(X[b]-X[a])[ok]; return out
for n in (30,60,240,1440): S['r%d'%n]=past(n)/ (np.exp(S['lv'])*np.sqrt(np.maximum(n,1)/60.*.8))
F=['dev1h','dev4h','dev1d','dev3d','term','nx','r30','r60','r240','r1440','lv']
for k in F: P[k]=S[k].to_numpy()[P['i0'].to_numpy()]
P['m0']=P['t0']%1440; P.to_pickle('pairs.pkl'); S.to_pickle('snaps.pkl')
if __name__=='__main__':
    days=np.array(sorted(P['fd0'].unique())); half=days[len(days)//2]; ok=(P['U1']>.3)&np.isfinite(P['res'])&(P['u'].abs()<4)
    print('residual sd by horizon',{h:round(P.res[ok&(P.h==h)].std(),4) for h in HS},'mean',{h:round(P.res[ok&(P.h==h)].mean(),4) for h in HS})
    print('correlation with the residual: first half / second half of the days')
    for k in F:
        r=[]
        for h in HS:
            q=P[ok&(P.h==h)&np.isfinite(P[k])]; a=q[q.fd0<half]; b=q[q.fd0>=half]; c=lambda z: np.corrcoef(np.clip(z[k],*np.nanquantile(z[k],[.02,.98])),np.clip(z.res,*np.nanquantile(z.res,[.02,.98])))[0,1] if len(z)>40 else np.nan
            r.append('%+.2f/%+.2f'%(c(a),c(b)))
        print('%-6s'%k,'  '.join(r))
    print('mean residual by time of day of t0, h=60 and 240 (all days; first/second half)')
    for m in sorted(P['m0'].unique()):
        r=[]
        for h in (15,30,60,240,960):
            q=P[ok&(P.h==h)&(P.m0==m)]; 
            if len(q)<25: r.append('   -   '); continue
            r.append('%+.3f(%+.3f/%+.3f)'%(q.res.mean(),q[q.fd0<half].res.mean(),q[q.fd0>=half].res.mean()))
        print('%02d:%02d'%(m//60,m%60),'  '.join(r))
