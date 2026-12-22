"""Does the gap between future and option-implied forward return to where it was? Walk-forward."""
from clk import *
P=pd.read_pickle('pairs.pkl'); days=np.array(sorted(P.fd0.unique())); S=pd.read_pickle('snaps.pkl').sort_values(['sid','t']); S['bdS']=np.nan
for sid,q in S.groupby('sid'):
    t=q.t.to_numpy(); v=q.basis.to_numpy(); m=t%1440; cl=(m>=795)&(m<=825); tc=t[cl]; vc=v[cl]
    for j,ix in enumerate(q.index):
        a=np.searchsorted(tc,t[j]-31)-1
        while a>=0 and (t[j]//1440==tc[a]//1440 and m[j]<=825): a-=1
        if a>=0 and t[j]-tc[a]<5*1440: S.loc[ix,'bdS']=v[j]-vc[a]
for n,mn in ((60,2),(1440,8)):
    out=pd.Series(np.nan,index=S.index)
    for sid,q in S.groupby('sid'):
        t=q.t.to_numpy(); v=q.basis.to_numpy()
        for j in range(len(t)):
            a=np.searchsorted(t,t[j]-n)
            if j-a>=mn: out[q.index[j]]=v[j]-v[a:j].mean()
    S['bd%d'%n]=out
S=S.sort_index(); 
for k in ('bdS','bd60','bd1440'): P[k]=np.clip(S[k].to_numpy()[P.i0.to_numpy()],-150,150)
ok=(P.u.abs()<4)&np.isfinite(P.s01)&(P.exp-P.t1>=20); Q=P[ok].reset_index(drop=True); fd=Q.fd0.to_numpy(); fd1=Q.fd1.to_numpy(); h=Q.h.to_numpy(); dT=Q.dTX.to_numpy(); dF=Q.dF.to_numpy(); e_=lambda t:1-np.exp(-h/t)
P.to_pickle('pairs_g.pkl'); S.to_pickle('snaps_g.pkl')
if __name__!='__main__': raise ImportError('experiment only')
SETS={'base':[],'settlement gap':['bdS'],'1h average':['bd60'],'1h + 1 day':['bd60','bd1440']}; R={k:np.full(len(Q),np.nan) for k in SETS}
for a in range(20,len(days),2):
    d0=days[a]; tr=fd1<d0; te=(fd>=d0)&(fd<(days[a+2] if a+2<len(days) else 10**9)); w=1/np.sqrt(np.maximum(h,15)/60.)
    for k,v in SETS.items():
        X=np.column_stack([dT]+[np.nan_to_num(Q[c].to_numpy())*e_(t) for c in v for t in (60,960)]); A=X[tr]*w[tr,None]; y=dF[tr]*w[tr]; hw=np.ones(len(y))
        for _ in range(4): G=(A*hw[:,None]).T@(A*hw[:,None]); c=np.linalg.solve(G+.02*np.diag(np.diag(G)+1e-9)*np.r_[0,np.ones(X.shape[1]-1)],(A*hw[:,None]).T@(y*hw)); r=y-A@c; s=1.4826*np.median(np.abs(r)); hw=np.sqrt(np.minimum(1,2*s/np.maximum(np.abs(r),1e-9)))
        R[k][te]=dF[te]-X[te]@c
t=np.isfinite(R['base']); H=h[t]; dd=fd[t]; b=np.abs(R['base'][t]); L=dd<days[40]
for k in R: e=np.abs(R[k][t]); g=lambda m:'%.2f (%+.1f%%)'%(e[m].mean(),100*(e[m].mean()/b[m].mean()-1)); per=np.array([e[dd==x].mean()-b[dd==x].mean() for x in np.unique(dd)]); print(k.ljust(16),'all',g(H>0),'| 15-60',g(H<=60),'| 120-480',g((H>=120)&(H<=480)),'| 960+',g(H>=960),'| days 21-40',g(L),'41-60',g(~L),'| better %d/%d'%((per<0).sum(),len(per)))
