"""Fit block multipliers of the variance clock (and the level response) to what option prices did; judge out of sample by days."""
from base import *
from scipy.optimize import least_squares
P=pd.read_pickle('pairs.pkl'); cal=D.cal; lo,hi=D.m_lo,D.m_hi; mins=np.arange(lo,hi); mod=mins%1440; st=cal.state(mins)
def weights(prof): return clock3.minute_weights(prof,cal,lo,hi,gap_nd_mult=0.35,us_closed_units=6.0)
BL=[('0845',lambda:(st==1)&(mod>=525)&(mod<540)),('0900',lambda:(st==1)&(mod>=540)&(mod<555)),('0915',lambda:(st==1)&(mod>=555)&(mod<615)),('1015',lambda:(st==1)&(mod>=615)&(mod<690)),('1130',lambda:(st==1)&(mod>=690)&(mod<750)),
    ('1230',lambda:(st==1)&(mod>=750)&(mod<780)),('1300',lambda:(st==1)&(mod>=780)&(mod<825)),('gapdn',lambda:(st==3)&(mod>=825)&(mod<900)),('1500',lambda:(st==2)&(mod>=900)&(mod<1020)),('1700',lambda:(st==2)&(mod>=1020)&(mod<1260)),
    ('2100',lambda:(st==2)&(mod>=1260)),('0000',lambda:(st==2)&(mod<300)),('gapnd',lambda:(st==3)&(mod>=300)&(mod<525)),('long',lambda:st==0)]
NB=len(BL); MASK=[f() for _,f in BL]; WIN=25
def cums(w): return [np.concatenate([[0.],np.cumsum(np.where(m,w,0)/60.)]) for m in MASK]
def Vmat(C,t,e):
    """remaining variance by block for the settlement of minute e (13:30): full weight before 13:00, the averaging law from 13:00 to 13:25; last column: the same for the final hour before 13:30 only"""
    t=np.asarray(t); e=np.asarray(e); ws=e-30; we=e-5; c=lambda a,m: a[np.clip(m-lo,0,len(a)-1)]
    def rem(a,t): tt=np.minimum(t,ws); ti=np.clip(t,ws,we); r=(we-ti)/float(WIN); return c(a,ws)-c(a,tt)+r*r*(c(a,we)-c(a,ti))/3.
    V=np.column_stack([rem(a,t) for a in C]); tl=np.maximum(t,e-60); K=np.column_stack([rem(a,tl) for a in C]); return V,K
def split_units(V,K,th,kap): return V@th+(kap-1.)*(K@th)
class Fit:
    def __init__(s,prof,free=None,rid=8.): s.C=cums(weights(prof)); s.rid=rid
    def data(s,q): s.V0,s.K0=Vmat(s.C,q.t0.to_numpy(),q.exp.to_numpy()); s.V1,s.K1=Vmat(s.C,q.t1.to_numpy(),q.exp.to_numpy()); return s
def resid(V0,K0,V1,K1,q,z,use):
    th=np.ones(NB); th[use]=np.exp(z[3:3+len(use)]); kap=np.exp(z[-1]); U0=split_units(V0,K0,th,kap); U1=split_units(V1,K1,th,kap); u=np.clip(q.u.to_numpy(),-3,3); br=q.br10.to_numpy()
    return np.log(q.s01.to_numpy()/q.s00.to_numpy())-.5*np.log(np.maximum(U1,1e-9)/np.maximum(U0,1e-9))-((z[0]+z[1]*br)*u+z[2]*u*u),U0,U1
def fit(C,q,use,rid=1.):
    V0,K0=Vmat(C,q.t0.to_numpy(),q.exp.to_numpy()); V1,K1=Vmat(C,q.t1.to_numpy(),q.exp.to_numpy()); w=1/np.sqrt(np.maximum(q.h.to_numpy(),15)/60.); w=w/np.sqrt(len(w))
    f=lambda z: np.concatenate([w*resid(V0,K0,V1,K1,q,z,use)[0],rid*z[3:3+len(use)]/100.,[rid*(z[-1]-np.log(1.25))/100.]])
    z0=np.r_[-.075,.71,.018,np.zeros(len(use)),np.log(1.25)]; r=least_squares(f,z0,loss='soft_l1',f_scale=.05/np.sqrt(len(w))*1.0); return r.x
def score(C,q,z,use):
    V0,K0=Vmat(C,q.t0.to_numpy(),q.exp.to_numpy()); V1,K1=Vmat(C,q.t1.to_numpy(),q.exp.to_numpy()); return resid(V0,K0,V1,K1,q,z,use)
if __name__=='__main__':
    days=np.array(sorted(P.fd0.unique())); ok=(P.u.abs()<4)&np.isfinite(P.s01)&np.isfinite(P.br10)&(P.exp-P.t1>=45); P=P[ok]; use=[i for i in range(NB) if BL[i][0]!='1015']; names=[BL[i][0] for i in use]
    prof=clock3.profile(D.cyc); C=cums(weights(prof))
    for nm,q in (('all',P),('first 30 days',P[P.fd0<days[30]]),('last 30 days',P[P.fd0>=days[30]])):
        z=fit(C,q,use); print(nm.ljust(14),'g',np.round(z[:3],3),'kappa %.2f'%np.exp(z[-1]),' '.join('%s %.2f'%(a,b) for a,b in zip(names,np.exp(z[3:-1]))))
