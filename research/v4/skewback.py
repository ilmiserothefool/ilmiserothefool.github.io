"""Does the shape of the smile return to its shape at the last settlement?"""
from clk import *
P=pd.read_pickle('pairs_g.pkl'); S=pd.read_pickle('snaps_g.pkl').sort_values(['sid','t']); days=np.array(sorted(P.fd0.unique())); iS=pd.Series(-1,index=S.index)
for sid,q in S.groupby('sid'):
    t=q.t.to_numpy(); m=t%1440; cl=np.where((m>=795)&(m<=825))[0]; tc=t[cl]; ix=q.index.to_numpy()
    for j in range(len(t)):
        a=np.searchsorted(tc,t[j]-31)-1
        while a>=0 and (t[j]//1440==tc[a]//1440 and m[j]<=825): a-=1
        if a>=0 and t[j]-tc[a]<5*1440: iS[ix[j]]=ix[cl[a]]
S=S.sort_index(); iS=iS.sort_index().to_numpy(); np.save('iS.npy',iS)
ok=(P.u.abs()<4)&np.isfinite(P.s01)&(P.exp-P.t1>=20); Q=P[ok].reset_index(drop=True); fd=Q.fd0.to_numpy(); half=days[30]; h=Q.h.to_numpy(); i0=Q.i0.to_numpy(); i1=Q.i1.to_numpy(); s0=Q.s00.to_numpy(); s1=Q.s01.to_numpy(); L=np.clip(np.log(Q.U0/Q.U1).to_numpy(),0,2.5); j=iS[i0]; sS=S.s0.to_numpy()[np.maximum(j,0)]; xlo=S.xlo.to_numpy(); xhi=S.xhi.to_numpy()
for z in (-2,-1.5,-1,1,1.5,2):
    a=np.log(D.interp(i0,z*s0)/s0); b=np.log(D.interp(i1,z*s1)/s1); c=np.log(D.interp(np.maximum(j,0),z*sS)/sS); good=(j>=0)&np.isfinite(a)&np.isfinite(b)&np.isfinite(c)
    for i_,s_ in ((i0,s0),(i1,s1),(np.maximum(j,0),sS)): good&=(z*s_>=xlo[i_])&(z*s_<=xhi[i_])
    y=np.clip(b-a-L*z*(.0248 if z>0 else .0074),-.4,.4); x=np.clip(a-c,-.4,.4); r=[]
    for lo_,hi_ in ((15,60),(120,480),(960,2880)):
        o=[]
        for m in (fd<half,fd>=half): k=good&m&(h>=lo_)&(h<=hi_); o.append('%+.2f'%np.polyfit(x[k],y[k],1)[0]); 
        k=good&(h>=lo_)&(h<=hi_); sl=np.polyfit(x[k],y[k],1); o.append('sd %.3f->%.3f'%(y[k].std(),(y[k]-np.polyval(sl,x[k])).std())); r.append('/'.join(o[:2])+' '+o[2])
    print('z %+.1f slope on change since settlement (halves), spread before->after:'%z,'  |  '.join(r),' sd of change %.3f'%x[good].std())
