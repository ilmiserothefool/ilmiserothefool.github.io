from clk import *
P=pd.read_pickle('pairs.pkl'); days=np.array(sorted(P.fd0.unique())); ok=(P.u.abs()<4)&np.isfinite(P.s01)&np.isfinite(P.br10)&(P.exp-P.t1>=20); Q=P[ok].reset_index(drop=True); fd=Q.fd0.to_numpy(); fd1=Q.fd1.to_numpy(); h=Q.h.to_numpy(); START=20; STEP=2
for k in ('dev1h','dev4h','dev1d','dev3d','devS','r60','r240'): Q[k]=np.clip(Q[k].to_numpy(),-.35,.35) if k[0]=='d' else np.clip(Q[k].to_numpy(),-3,3)
Q['d4S']=np.where(np.isfinite(Q.dev4h),Q.dev4h,Q.devS); m0=Q.t0.to_numpy()%1440
def basis(names):
    X=[]
    for n in names:
        v=np.nan_to_num(Q[n].to_numpy()); 
        for tau in (60,960): X.append(v*(1-np.exp(-h/tau)))
        if n in('dev1h','dev4h','d4S'): X.append(v)
    return np.column_stack(X)
SETS={'dev1h':['dev1h'],'dev4h':['dev4h'],'dev1h+4h':['dev1h','dev4h'],'devS':['devS'],'d4S':['d4S'],'dev1h+4h+1d':['dev1h','dev4h','dev1d'],'dev4h+devS':['dev4h','devS']}
def tod():
    X=[]; e=lambda tau: 1-np.exp(-h/tau)
    for a,b in ((525,540),(540,555),(555,600),(900,915),(915,945)): m=((m0>=a)&(m0<b)).astype(float); X+= [m*e(30)]
    return np.column_stack(X)
def pts(m,res): return .4*Q.F1.to_numpy()[m]*Q.s01.to_numpy()[m]*np.abs(np.exp(-res)-1)
def rfit(X,y,w,rid):
    A=X*w[:,None]; b=y*w; hw=np.ones(len(b)); 
    for _ in range(4):
        G=(A*hw[:,None]).T@(A*hw[:,None]); c=np.linalg.solve(G+rid*np.diag(np.diag(G)+1e-12),(A*hw[:,None]).T@(b*hw)); r=b-A@c; s=1.4826*np.median(np.abs(r))+1e-12; hw=np.sqrt(np.minimum(1,2*s/np.maximum(np.abs(r),1e-12)))
    return c
BX={k:basis(v) for k,v in SETS.items()}; BX['tod']=tod(); BX['dev1h+4h+tod']=np.column_stack([BX['dev1h+4h'],BX['tod']]); BX['devS+tod']=np.column_stack([BX['devS'],BX['tod']]); R={k:np.full(len(Q),np.nan) for k in ['base']+list(BX)}; CO={}
if __name__=='__main__':
    for a in range(START,len(days),STEP):
        d0=days[a]; tr=fd1<d0; te=(fd>=d0)&(fd<(days[a+STEP] if a+STEP<len(days) else 10**9)); prof=clock3.profile(D.cyc,upto_day=int(d0)); C=cums(weights(prof)); z=fit(C,Q[tr],[],0.); r0=score(C,Q[tr],z,[])[0]; r1=score(C,Q[te],z,[])[0]; R['base'][te]=r1; w=1/np.sqrt(np.maximum(h[tr],15)/60.)
        for k,X in BX.items(): c=rfit(X[tr],r0,w,.02); R[k][te]=r1-X[te]@c; CO[k]=c
    t=np.isfinite(R['base']); H=h[t]; dd=fd[t]; b=pts(t,R['base'][t]); exd=((Q.exp//1440)==(Q.t0//1440)).to_numpy()[t]; print('test pairs',t.sum(),'days',len(np.unique(dd)))
    for k in R:
        e=pts(t,R[k][t]); g=lambda m: '%.2f (%+.1f%%)'%(e[m].mean(),100*(e[m].mean()/b[m].mean()-1)); per=np.array([e[dd==x].mean()-b[dd==x].mean() for x in np.unique(dd)]); L=dd<days[40]
        print(k.ljust(13),'all',g(H>0),'| expiry',g(exd),'| 15-60',g(H<=60),'| 120-480',g((H>=120)&(H<=480)),'| 960+',g(H>=960),'| days 21-40',g(L),'41-60',g(~L),'| better %d/%d, diff %.2f se %.2f'%((per<0).sum(),len(per),per.mean(),per.std()/np.sqrt(len(per))))
    for k in ('dev1h','dev4h','dev1h+4h','devS'): print(k,np.round(CO[k],3))
