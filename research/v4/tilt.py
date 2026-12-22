from clk import *
P=pd.read_pickle('pairs.pkl'); days=np.array(sorted(P.fd0.unique())); z_=np.load(B+'/wf3.npz',allow_pickle=True); f={k:z_[k] for k in z_.files}; ok=np.isfinite(f['p'])&(f['f_act']>0)&(f['f_exp0']-f['f_t1']>=15); f={k:v[ok] for k,v in f.items()}; print('trades',ok.sum())
ok=(P.u.abs()<4)&np.isfinite(P.s01)&(P.exp-P.t1>=20); Q=P[ok].reset_index(drop=True); xlo=S.xlo.to_numpy(); xhi=S.xhi.to_numpy(); i0=Q.i0.to_numpy(); i1=Q.i1.to_numpy(); s0=Q.s00.to_numpy(); s1=Q.s01.to_numpy(); L=np.clip(np.log(Q.U0/Q.U1).to_numpy(),0,2.5); h=Q.h.to_numpy()
def tilt_fit(d0,rows=None):
    """slopes of ln[s(z)/s(0)] change per unit of ln(U0/U1) and z, put side and call side, from pairs known before day d0"""
    m=(Q.fd1.to_numpy()<d0)&(h>=30); out=[]
    for zs in ((-2.5,-2,-1.5,-1),(1,1.5,2,2.5)):
        num=den=0
        for z in zs:
            k=m&(z*s0>=xlo[i0])&(z*s0<=xhi[i0])&(z*s1>=xlo[i1])&(z*s1<=xhi[i1]); y=np.clip(np.log(D.interp(i1[k],z*s1[k])/s1[k]*s0[k]/D.interp(i0[k],z*s0[k])),-.5,.5); g=np.isfinite(y); x=L[k][g]*z; num+=(x*y[g]).sum(); den+=(x*x).sum()
        out.append(num/den)
    return out
if __name__!='__main__': raise SystemExit
K=f['f_K']; F1=f['F1']; call=f['f_call']; act=f['f_act']; sa=f['satm']; Lf=np.clip(-np.log(np.maximum(f['frac'],1e-9)),0,2.5); z=np.clip(np.log(K/F1)/sa,-3,3); fd=f['f_fd0']; p2=np.array(f['p']); tab=[]
for d in np.unique(fd):
    if (days<d).sum()<10: continue
    a,b=tilt_fit(d); m=fd==d; tab.append((d,a,b)); s=f['s1'][m]*np.exp(Lf[m]*np.where(z[m]>0,b*z[m],a*z[m])); p2[m]=q3.black(F1[m],K[m],s,call[m])
print('slopes put/call over time',[(round(a,4),round(b,4)) for _,a,b in tab[::8]])
use=fd>=tab[0][0]; tv=np.where(call,K>=F1,K<F1); e0=np.abs(f['p']-act); e1=np.abs(p2-act); H=f['f_h']; dd=fd; half=days[35]
def line(n,m): 
    m=m&use; per=[(e1[m&(dd==x)].mean()-e0[m&(dd==x)].mean()) for x in np.unique(dd[m]) if (m&(dd==x)).sum()>50]; r0=(e0[m]/np.maximum(act[m],1)); r1=(e1[m]/np.maximum(act[m],1)); b0=np.log(np.maximum(f['p'][m],.1)/np.maximum(act[m],.1)); b1=np.log(np.maximum(p2[m],.1)/np.maximum(act[m],.1))
    print(n.ljust(30),'n %6d  MAE %.2f -> %.2f (%+.1f%%)  median rel err %.1f%% -> %.1f%%  bias(log) %+.3f -> %+.3f  days better %d/%d'%(m.sum(),e0[m].mean(),e1[m].mean(),100*(e1[m].mean()/e0[m].mean()-1),100*np.median(r0),100*np.median(r1),np.median(b0),np.median(b1),sum(x<0 for x in per),len(per)))
A=np.abs(z)
for n,m in (('near the money',A<.5),('calls 0.5-1.5 sd out',tv&call&(z>=.5)&(z<1.5)),('calls 1.5-3 sd out',tv&call&(z>=1.5)),('puts 0.5-1.5 sd out',tv&~call&(z<=-.5)&(z>-1.5)),('puts 1.5-3 sd out',tv&~call&(z<=-1.5)),('calls 1.5+, h>=960',tv&call&(z>=1.5)&(H>=960)),('calls 1.5+, h<=240',tv&call&(z>=1.5)&(H<=240)),('puts 1.5+, h>=960',tv&~call&(z<=-1.5)&(H>=960)),('all wings, earlier days',tv&(A>=1)&(dd<half)),('all wings, later days',tv&(A>=1)&(dd>=half)),('everything',A<99)): line(n,m)
np.savez('/home/claude/data/work5/tilt.npz',tab=np.array(tab))
