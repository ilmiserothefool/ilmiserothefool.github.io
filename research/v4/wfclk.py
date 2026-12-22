from clk import *
days=np.array(sorted(P.fd0.unique())); ok=(P.u.abs()<4)&np.isfinite(P.s01)&np.isfinite(P.br10)&(P.exp-P.t1>=20); Q=P[ok].reset_index(drop=True); fd=Q.fd0.to_numpy(); fd1=Q.fd1.to_numpy()
allb=[i for i in range(NB) if BL[i][0]!='1015']; only=[i for i in range(NB) if BL[i][0]=='0915']
VAR={'base':([],0.),'0915 only':(only,1.),'blocks r1':(allb,1.),'blocks r3':(allb,3.),'blocks r10':(allb,10.),'blocks r30':(allb,30.)}
def pts(q,res): return .4*q.F1.to_numpy()*q.s01.to_numpy()*np.abs(np.exp(-res)-1)          # error of the at-the-money price when the level is off by res
R={k:np.full(len(Q),np.nan) for k in VAR}; START=20; STEP=4
def go(var,q,te,C):
    use,rid=var; z=fit(C,q,use,rid); r=score(C,te,z,use)[0]; return r,z
if __name__=='__main__':
    for a in range(START,len(days),STEP):
        d0=days[a]; tr=Q[fd1<d0]; m=(fd>=d0)&(fd<(days[a+STEP] if a+STEP<len(days) else 10**9)); prof=clock3.profile(D.cyc,upto_day=int(d0)); C=cums(weights(prof))
        for k,v in VAR.items(): R[k][m]=go(v,tr,Q[m],C)[0]
    t=np.isfinite(R['base']); q=Q[t]; b=pts(q,R['base'][t]); exd=((q.exp//1440)==(q.t0//1440)).to_numpy(); print('test pairs',t.sum(),'days',len(np.unique(fd[t])))
    for k in VAR:
        e=pts(q,R[k][t]); g=lambda m: '%.2f (%+.1f%%)'%(e[m].mean(),100*(e[m].mean()/b[m].mean()-1)); h=q.h.to_numpy(); print(k.ljust(11),'all',g(np.ones(len(e),bool)),'| expiry day',g(exd),'| other',g(~exd),'| h<=60',g(h<=60),'| 120-480',g((h>=120)&(h<=480)),'| >=960',g(h>=960))
    dd=fd[t]; 
    for k in list(VAR)[1:]: e=pts(q,R[k][t]); per=np.array([e[dd==x].mean()-b[dd==x].mean() for x in np.unique(dd)]); print(k,'days better %d/%d'%((per<0).sum(),len(per)),'mean diff %.3f se %.3f'%(per.mean(),per.std()/np.sqrt(len(per))))
