from base import *
P=pd.read_pickle('pairs.pkl'); prof,ck,par=wf3.fit(None); P['m0']=P.t0%1440; P['m1']=P.t1%1440
E=P[(P.exp//1440==P.t0//1440)&(P.t0//1440==P.t1//1440)&(P.u.abs()<4)&np.isfinite(P.s01)].copy(); days=np.array(sorted(E.fd0.unique())); half=days[len(days)//2]; print('expiry days',len(days))
L=np.log(P.U1/P.U0)
print('15-minute steps on the expiry day: residual of ln(s) by start time: mean, se, halves; clock share of the step')
Q=E[E.h==15]
for m,q in Q.groupby('m0'):
    print('%02d:%02d n%2d  %+.3f (se %.3f)  %+.3f/%+.3f   U0 %.2f  ln var step clock %.3f actual %.3f'%(m//60,m%60,len(q),q.res.mean(),q.res.std()/np.sqrt(len(q)),q[q.fd0<half].res.mean(),q[q.fd0>=half].res.mean(),q.U0.mean(),np.log(q.U1/q.U0).mean(),(np.log(q.U1/q.U0)+2*q.res).mean()))
