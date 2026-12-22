from clk import *
P=pd.read_pickle('pairs.pkl'); days=np.array(sorted(P.fd0.unique())); ok=(P.u.abs()<4)&np.isfinite(P.s01)&(P.exp-P.t1>=20); Q=P[ok].reset_index(drop=True); fd=Q.fd0.to_numpy(); half=days[30]; h=Q.h.to_numpy(); u=np.clip(Q.u.to_numpy(),-3,3); L=np.log(Q.U0/Q.U1).to_numpy(); i0=Q.i0.to_numpy(); i1=Q.i1.to_numpy(); s0=Q.s00.to_numpy(); s1=Q.s01.to_numpy(); xlo=S.xlo.to_numpy(); xhi=S.xhi.to_numpy()
print('change of the smile ratio s(z)/s(0) between t0 and t1, by standardised strike z')
for z in (-3,-2.5,-2,-1.5,-1,-.5,.5,1,1.5,2,2.5):
    a=D.interp(i0,z*s0)/s0; b=D.interp(i1,z*s1)/s1; y=np.log(b/a); inside=(z*s0>=xlo[i0])&(z*s0<=xhi[i0])&(z*s1>=xlo[i1])&(z*s1<=xhi[i1])&np.isfinite(y); y=np.clip(y,-.5,.5)
    row=[]
    for nm,m in (('1st',fd<half),('2nd',fd>=half)):
        k=inside&m&(h>=30); X=np.column_stack([np.ones(k.sum()),L[k],u[k],u[k]**2]); c=np.linalg.lstsq(X,y[k],rcond=None)[0]; row.append('%s n%5d const %+.3f lnU %+.3f u %+.3f u2 %+.3f | sd %.3f mean %+.3f'%(nm,k.sum(),*c,y[k].std(),y[k].mean()))
    print('z %+.1f '%z,'   '.join(row),'  smile level s(z)/s0 %.2f'%np.nanmedian(a[inside]))
