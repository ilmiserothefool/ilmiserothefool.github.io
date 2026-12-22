from clk import *
P=pd.read_pickle('pairs.pkl'); days=np.array(sorted(P.fd0.unique())); ok=(P.u.abs()<4)&np.isfinite(P.s01)&np.isfinite(P.br10)&(P.exp-P.t1>=20); Q=P[ok].reset_index(drop=True); fd=Q.fd0.to_numpy(); fd1=Q.fd1.to_numpy(); h=Q.h.to_numpy(); START=20; STEP=2
half=days[30]; u=np.clip(Q.u.to_numpy(),-3,3); res=Q.res.to_numpy(); lv=Q.lv.to_numpy()
print('mean residual by size of move (sd units), halves')
for a,b in ((-4,-2),(-2,-1.2),(-1.2,-.7),(-.7,-.3),(-.3,0),(0,.3),(.3,.7),(.7,1.2),(1.2,2),(2,4)):
    r=[]
    for lo_,hi_ in ((15,60),(120,480),(960,2880)):
        m=(u>=a)&(u<b)&(h>=lo_)&(h<=hi_); r.append('%+.3f/%+.3f n%d'%(res[m&(fd<half)].mean() if (m&(fd<half)).sum()>8 else np.nan,res[m&(fd>=half)].mean() if (m&(fd>=half)).sum()>8 else np.nan,m.sum()))
    print('u %+.1f..%+.1f '%(a,b),'   '.join(r))
from wfrev import rfit,basis,BX,pts
br=Q.br10.to_numpy(); lh=np.log(h/120.); lU=np.log(Q.U0.to_numpy()/20.); LV=lv-np.nanmean(lv)
CAND={'|u|':[np.abs(u)],'u+,u+2':[np.maximum(u,0),np.maximum(u,0)**2],'u*lnh':[u*lh],'u*lnU':[u*lU],'u2*lnU':[u*u*lU],'lnU':[lU,lU*lh*0+1],'u*lv':[u*LV],'u2*lv':[u*u*LV],'u*br':[u*u*br],'const by h':[1-np.exp(-h/60.),1-np.exp(-h/960.)],'u3':[u**3]}
X0=BX['dev1h+4h+tod']; R={k:np.full(len(Q),np.nan) for k in ['base','lev']+list(CAND)+['all resp']}
for a in range(START,len(days),STEP):
    d0=days[a]; tr=fd1<d0; te=(fd>=d0)&(fd<(days[a+STEP] if a+STEP<len(days) else 10**9)); prof=clock3.profile(D.cyc,upto_day=int(d0)); C=cums(weights(prof)); z=fit(C,Q[tr],[],0.); r0=score(C,Q[tr],z,[])[0]; r1=score(C,Q[te],z,[])[0]; w=1/np.sqrt(np.maximum(h[tr],15)/60.); R['base'][te]=r1; c=rfit(X0[tr],r0,w,.02); R['lev'][te]=r1-X0[te]@c
    for k,v in list(CAND.items())+[('all resp',[x for n in ('|u|','u*lnh','u*lnU','u*lv') for x in CAND[n]])]: X=np.column_stack([X0]+v); X=np.nan_to_num(X); c=rfit(X[tr],r0,w,.02); R[k][te]=r1-X[te]@c
t=np.isfinite(R['base']); H=h[t]; dd=fd[t]; b=pts(t,R['base'][t]); U=np.abs(u[t]); L=dd<days[40]
for k in R:
    e=pts(t,R[k][t]); g=lambda m: '%.2f (%+.1f%%)'%(e[m].mean(),100*(e[m].mean()/b[m].mean()-1)); per=np.array([e[dd==x].mean()-b[dd==x].mean() for x in np.unique(dd)])
    print(k.ljust(11),'all',g(H>0),'| 15-60',g(H<=60),'| 120-480',g((H>=120)&(H<=480)),'| 960+',g(H>=960),'| |u|>1',g(U>1),'| days 21-40',g(L),'41-60',g(~L),'| better %d/%d'%((per<0).sum(),len(per)))
