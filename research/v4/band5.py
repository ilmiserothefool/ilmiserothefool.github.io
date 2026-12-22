"""Coverage of the 80 % band with the v4 prices, with the multipliers now in use and with refitted ones."""
import runpy, sys, json, numpy as np
from final6 import *
for a in range(20,len(days),STEP):
    d0=days[a]; te=(dd>=d0)&(dd<(days[a+STEP] if a+STEP<len(days) else 10**9)); lev[te]=XF[te]@lev_fit(d0); ka[te],kb[te]=tilt_fit(d0); c_=gap_fit(d0); shift[te]=G60[te]*c_[1]+G960[te]*c_[2]
F1o=F1.copy(); F1=F1+shift; lm=np.log(K/F1); s2=sa*np.exp(lev); z=np.clip(lm/s2,-3,3); s4=s2*shape(i0,lm,s2,f['f_s00'])*np.exp(Lf*np.where(z>0,kb*z,ka*z)); b4=q3.black(F1,K,s4,call); fl=.5*e_(H,30)*np.exp(-b4/5); p4=b4+fl
np.savez_compressed('/home/claude/data/bars_all/wf4.npz',p=p4,b=b4,s1=s4,satm=s2,p3=f['p'],s13=f['s1'],F1=F1,**{k:f[k] for k in ('sy','sb','u','U1','f_act','f_K','f_call','f_h','f_exp0','f_t0','f_t1','f_fd0')})
def half_(b,p,s,q=1.2816):
    up_v=q3.black(F1,K,s*np.exp(q*f['sy']),call)-b; dn_v=b-q3.black(F1,K,s*np.exp(-q*f['sy']),call); pu=q3.black(F1+q*f['sb'],K,s,call)-b; pd_=q3.black(F1-q*f['sb'],K,s,call)-b
    ub=np.maximum(np.maximum(pu,pd_),0); db=np.maximum(-np.minimum(pu,pd_),0); nz=np.maximum(.01*p,.3); return np.sqrt(dn_v**2+db**2+nz**2),np.sqrt(up_v**2+ub**2+nz**2)
lam4=json.load(open(B+'/lam4.json')); T=np.array(lam4['lam']); mu=np.array(lam4['mu']); uu=np.abs(f['u']); tte=(f['f_exp0']-f['f_t1'])/60.; bu=np.digitize(uu,lam4['UB']); bt=np.digitize(tte,lam4['TB']); bh=np.searchsorted(HS,H); L=T[bu,bt]*mu[bh]
dn4,up4=half_(b4,p4,s4); F1n=F1; F1=F1o; dn3,up3=half_(f['p'],f['p'],f['s1']); F1=F1n; A=np.abs(z); tv=np.where(call,K>=F1,K<F1); ok=f['U1']>.02; half=days[40]
def cv(p,dn,up,m): lo=np.maximum(p-L*dn,0); hi=p+L*up; return '%.1f%% (below %.1f above %.1f)'%(100*np.mean((act[m]>=lo[m])&(act[m]<=hi[m])),100*np.mean(act[m]<lo[m]),100*np.mean(act[m]>hi[m]))
for n,m in (('all, trades of 1 pt and more',act>=1),('near',(act>=1)&(A<=1.5)),('wings',(act>=1)&(A>1.5)),('predicted under 1 pt',tv&(f['p']<1)),('predicted 1-5',tv&(f['p']>=1)&(f['p']<5)),('expiry day',(act>=1)&(f['f_exp0']//1440==f['f_t0']//1440)),('days 21-40',(act>=1)&(dd<half)),('days 41-60',(act>=1)&(dd>=half)),('h<=60',(act>=1)&(H<=60)),('h>=960',(act>=1)&(H>=960))):
    m=m&ok; print(n.ljust(30),m.sum(),' v3',cv(f['p'],dn3,up3,m),' v4',cv(p4,dn4,up4,m))
