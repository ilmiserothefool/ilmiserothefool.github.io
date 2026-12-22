from clk import *
from wfrev import rfit,BX,pts
P=pd.read_pickle('pairs.pkl'); days=np.array(sorted(P.fd0.unique())); ok=(P.u.abs()<4)&np.isfinite(P.s01)&np.isfinite(P.br10)&(P.exp-P.t1>=20); Q=P[ok].reset_index(drop=True); fd=Q.fd0.to_numpy(); fd1=Q.fd1.to_numpy(); h=Q.h.to_numpy(); START=20; STEP=2
# session time axis in minutes: day session 08:45 -> 0..300, night 15:00 -> 400..1240
def ax(t): m=t%1440; return np.where((m>=525)&(m<=825),m-525,np.where(m>=900,m-900+400,m+1440-900+400)).astype(float)
def hats(x,kn):
    X=np.zeros((len(x),len(kn))); 
    for j in range(len(kn)): 
        y=np.zeros(len(kn)); y[j]=1; X[:,j]=np.interp(x,kn,y)
    return X
KN=[0,15,30,60,90,150,225,300,400,430,475,580,760,790,850,940,1090,1240]; KS=[0,15,45,90,180,300,400,460,600,780,900,1100,1240]
def prof_cols(kn,sc=None):
    a=hats(ax(Q.t1.to_numpy()),kn)-hats(ax(Q.t0.to_numpy()),kn); return a if sc is None else a*sc[:,None]
U0=Q.U0.to_numpy(); near=1/(1+U0/8.); exd=((Q.exp//1440)==(Q.t0//1440)).to_numpy()
SETS={'diurnal':prof_cols(KN),'diurnal coarse':prof_cols(KS),'diurnal x near':np.column_stack([prof_cols(KS),prof_cols(KS,near)]),'diurnal + rev':np.column_stack([prof_cols(KS),BX['dev1h+4h']]),'diurnal + devS':np.column_stack([prof_cols(KS),BX['devS']]),'diurnal x near + rev':np.column_stack([prof_cols(KS),prof_cols(KS,near),BX['dev1h+4h']]),'tod+rev (before)':BX['dev1h+4h+tod']}
R={k:np.full(len(Q),np.nan) for k in ['base']+list(SETS)}; CO={}
def run(rid):
    for a in range(START,len(days),STEP):
        d0=days[a]; tr=fd1<d0; te=(fd>=d0)&(fd<(days[a+STEP] if a+STEP<len(days) else 10**9)); prof=clock3.profile(D.cyc,upto_day=int(d0)); C=cums(weights(prof)); z=fit(C,Q[tr],[],0.); r0=score(C,Q[tr],z,[])[0]; r1=score(C,Q[te],z,[])[0]; w=1/np.sqrt(np.maximum(h[tr],15)/60.); R['base'][te]=r1
        for k,X in SETS.items(): X=np.nan_to_num(X); c=rfit(X[tr],r0,w,rid); R[k][te]=r1-X[te]@c; CO[k]=c
    t=np.isfinite(R['base']); H=h[t]; dd=fd[t]; b=pts(t,R['base'][t]); L=dd<days[40]; ex=exd[t]
    for k in R:
        e=pts(t,R[k][t]); g=lambda m: '%.2f (%+.1f%%)'%(e[m].mean(),100*(e[m].mean()/b[m].mean()-1)); per=np.array([e[dd==x].mean()-b[dd==x].mean() for x in np.unique(dd)])
        print(k.ljust(22),'all',g(H>0),'| expiry',g(ex),'| 15-60',g(H<=60),'| 120-480',g((H>=120)&(H<=480)),'| 960+',g(H>=960),'| days 21-40',g(L),'41-60',g(~L),'| better %d/%d diff %.2f se %.2f'%((per<0).sum(),len(per),per.mean(),per.std()/np.sqrt(len(per))))
if __name__=='__main__':
    for rid in (.02,.1,.3): print('ridge',rid); run(rid)
    print('profile (relative to 08:45)',dict(zip(KS,np.round(CO['diurnal coarse']-CO['diurnal coarse'][0],3))))
