from clk import *
z_=np.load(B+'/wf3.npz',allow_pickle=True); f={k:z_[k] for k in z_.files}; tab=np.load('tilt.npz')['tab']; ok=np.isfinite(f['p'])&(f['f_act']>0)&(f['f_exp0']-f['f_t1']>=15)&(f['f_fd0']>=tab[0][0]); f={k:v[ok] for k,v in f.items()}
K=f['f_K']; F1=f['F1']; call=f['f_call']; act=f['f_act']; sa=f['satm']; L=np.clip(-np.log(np.maximum(f['frac'],1e-9)),0,2.5); z=np.clip(np.log(K/F1)/sa,-3,3); tv=np.where(call,K>=F1,K<F1); H=f['f_h']; fd=f['f_fd0']; days=np.unique(fd); half=days[len(days)//2]; p0=f['p']
A=np.zeros(len(K)); Bc=np.zeros(len(K)); 
for d,a,b in tab: m=fd==d; A[m]=a; Bc[m]=b
pt=q3.black(F1,K,f['s1']*np.exp(L*np.where(z>0,Bc*z,A*z)),call)
# trades of the option's own price at t0 tell what is cheap now
def rep(n,p,m):
    r=np.abs(p[m]-act[m]); rel=r/np.maximum(act[m],.1); b=np.log(np.maximum(p[m],.05)/act[m]); return '%s MAE %.3f  rel %.0f%%  bias %+.2f'%(n,r.mean(),100*np.median(rel),np.median(b))
def add(p,c,d,tau): return p+c*(1-np.exp(-H/tau))*np.exp(-p/d)
from itertools import product
cheap=tv&(pt<8)
print('cheap options (predicted under 8 points):',cheap.sum())
best={}
for side,ms in (('calls',call),('puts',~call)):
    m1=cheap&ms&(fd<half); res=[]
    for c,d,tau in product((.3,.5,.7,.9,1.2,1.5),(1,2,3,5,8),(30,120,480)):
        q=add(pt[m1],c,d,tau) if False else pt[m1]+c*(1-np.exp(-H[m1]/tau))*np.exp(-pt[m1]/d); res.append((np.abs(np.log(np.maximum(q,.05)/act[m1])).mean()+.15*np.abs(q-act[m1]).mean(),c,d,tau))
    res.sort(); best[side]=res[0][1:]; print(side,'best on the first half',res[:3])
pf=pt.copy()
for side,ms in (('calls',call),('puts',~call)): c,d,tau=best[side]; pf[ms]=pt[ms]+c*(1-np.exp(-H[ms]/tau))*np.exp(-pt[ms]/d)
for nm,m in (('first half',fd<half),('second half (unseen)',fd>=half)):
    for a,b in ((0,.3),(.3,1),(1,3),(3,8),(8,20)):
        for side,ms in (('calls',call),('puts',~call)):
            k=tv&m&ms&(pt>=a)&(pt<b); print(nm,side,'pred %g-%g'%(a,b),'n',k.sum(),'|',rep('now',p0,k),'|',rep('tilt',pt,k),'|',rep('tilt+floor',pf,k))
