"""Upper bound: can a flexible learner with every feature known at t0 predict the level error on unseen days?"""
from clk import *
from wfrev import pts
from sklearn.ensemble import HistGradientBoostingRegressor as G
from sklearn.linear_model import Ridge
P=pd.read_pickle('pairs.pkl'); days=np.array(sorted(P.fd0.unique())); ok=(P.u.abs()<4)&np.isfinite(P.s01)&np.isfinite(P.br10)&(P.exp-P.t1>=20); Q=P[ok].reset_index(drop=True); fd=Q.fd0.to_numpy(); fd1=Q.fd1.to_numpy(); h=Q.h.to_numpy()
X=pd.DataFrame(dict(h=np.log(h),U0=np.log(Q.U0),U1=np.log(Q.U1.clip(lower=.01)),u=Q.u,au=Q.u.abs(),br=Q.br10,lv=Q.lv,d1=Q.dev1h,d4=Q.dev4h,d1d=Q.dev1d,d3d=Q.dev3d,dS=Q.devS,r30=Q.r30,r60=Q.r60,r240=Q.r240,r1440=Q.r1440,m0=(Q.t0%1440+900)%1440,m1=(Q.t1%1440+900)%1440,nx=Q.nx,dow=(Q.t0//1440)%7))
R={k:np.full(len(Q),np.nan) for k in ('base','gbm small','gbm','gbm heavy reg')}; START=20; STEP=4
for a in range(START,len(days),STEP):
    d0=days[a]; tr=fd1<d0; te=(fd>=d0)&(fd<(days[a+STEP] if a+STEP<len(days) else 10**9)); prof=clock3.profile(D.cyc,upto_day=int(d0)); C=cums(weights(prof)); z=fit(C,Q[tr],[],0.); r0=score(C,Q[tr],z,[])[0]; r1=score(C,Q[te],z,[])[0]; R['base'][te]=r1; w=1/np.maximum(h[tr],15)*60.; y=np.clip(r0,-.4,.4)
    for k,m in (('gbm small',G(max_iter=60,learning_rate=.05,max_leaf_nodes=6,min_samples_leaf=300,l2_regularization=5)),('gbm',G(max_iter=150,learning_rate=.05,max_leaf_nodes=12,min_samples_leaf=150,l2_regularization=5)),('gbm heavy reg',G(max_iter=40,learning_rate=.05,max_leaf_nodes=4,min_samples_leaf=600,l2_regularization=50))): m.fit(X[tr],y,sample_weight=w); R[k][te]=r1-m.predict(X[te])
t=np.isfinite(R['base']); H=h[t]; dd=fd[t]; b=pts(t,R['base'][t]) if False else None
pt=lambda res: .4*Q.F1.to_numpy()[t]*Q.s01.to_numpy()[t]*np.abs(np.exp(-res)-1); b=pt(R['base'][t]); L=dd<days[40]
for k in R: e=pt(R[k][t]); g=lambda m: '%.2f (%+.1f%%)'%(e[m].mean(),100*(e[m].mean()/b[m].mean()-1)); per=np.array([e[dd==x].mean()-b[dd==x].mean() for x in np.unique(dd)]); print(k.ljust(14),'all',g(H>0),'| 15-60',g(H<=60),'| 120-480',g((H>=120)&(H<=480)),'| 960+',g(H>=960),'| days 21-40',g(L),'41-60',g(~L),'| better %d/%d'%((per<0).sum(),len(per)))
