"""Walk-forward test of v4 = v3 + daily rhythm + fading of the change since the last settlement + smile tilt + floor for cheap options, on real trades."""
from clk import *
from wfrev import rfit
from diur import hats,ax,KS,prof_cols
P=pd.read_pickle('pairs.pkl'); S=pd.read_pickle('snaps.pkl'); days=np.array(sorted(P.fd0.unique())); ok=(P.u.abs()<4)&np.isfinite(P.s01)&np.isfinite(P.br10)&(P.exp-P.t1>=20); Q=P[ok].reset_index(drop=True); fd=Q.fd0.to_numpy(); fd1=Q.fd1.to_numpy(); h=Q.h.to_numpy()
ds=np.clip(np.nan_to_num(Q.devS.to_numpy()),-.35,.35); e_=lambda h,t: 1-np.exp(-h/t); XQ=np.column_stack([prof_cols(KS),ds*e_(h,60),ds*e_(h,960)])
z_=np.load(B+'/wf3.npz',allow_pickle=True); f={k:z_[k] for k in z_.files}; g=np.isfinite(f['p'])&(f['f_act']>0)&(f['f_exp0']-f['f_t1']>=15)&(f['f_fd0']>=days[20]); f={k:v[g] for k,v in f.items()}
K=f['f_K']; F1=f['F1']; call=f['f_call']; act=f['f_act']; H=f['f_h']; dd=f['f_fd0']; i0=f['f_i0']; sa=f['satm']; sx=f['s1']; Lf=np.clip(-np.log(np.maximum(f['frac'],1e-9)),0,2.5); dS=np.clip(np.nan_to_num(S.devS.to_numpy()[i0]),-.35,.35); XF=np.column_stack([hats(ax(f['f_t1']),KS)-hats(ax(f['f_t0']),KS),dS*e_(H,60),dS*e_(H,960)])
xlo=S.xlo.to_numpy(); xhi=S.xhi.to_numpy(); q0=Q.i0.to_numpy(); q1=Q.i1.to_numpy(); s0=Q.s00.to_numpy(); s1=Q.s01.to_numpy(); L=np.clip(np.log(Q.U0/Q.U1).to_numpy(),0,2.5)
def tilt_fit(d0):
    m=(fd1<d0)&(h>=30); out=[]
    for zs in ((-2.5,-2,-1.5,-1),(1,1.5,2,2.5)):
        num=den=0
        for z in zs:
            k=m&(z*s0>=xlo[q0])&(z*s0<=xhi[q0])&(z*s1>=xlo[q1])&(z*s1<=xhi[q1]); y=np.clip(np.log(D.interp(q1[k],z*s1[k])/s1[k]*s0[k]/D.interp(q0[k],z*s0[k])),-.5,.5); o=np.isfinite(y); x=L[k][o]*z; num+=(x*y[o]).sum(); den+=(x*x).sum()
        out.append(num/den)
    return out
def shape(i0,lm,satm,s00): return D.interp(i0,lm/(satm/s00))/s00      # s(K)/s_atm of the starting smile at the same standardised distance
lev=np.zeros(len(K)); ka=np.zeros(len(K)); kb=np.zeros(len(K)); STEP=2
def lev_fit(d0): 
    tr=fd1<d0; prof=clock3.profile(D.cyc,upto_day=int(d0) if d0<10**8 else None); C=cums(weights(prof)); z=fit(C,Q[tr],[],0.); r0=score(C,Q[tr],z,[])[0]; w=1/np.sqrt(np.maximum(h[tr],15)/60.); return rfit(XQ[tr],r0,w,.1)
def floor(p): return p+.5*e_(H,30)*np.exp(-p/5)
if __name__=='__main__':
    for a in range(20,len(days),STEP):
        d0=days[a]; te=(dd>=d0)&(dd<(days[a+STEP] if a+STEP<len(days) else 10**9)); c=lev_fit(d0); lev[te]=XF[te]@c; t=tilt_fit(d0); ka[te],kb[te]=t
    lm=np.log(K/F1); p0=f['p']
    def price(l,tl):
        s2=sa*np.exp(l); z=np.clip(lm/s2,-3,3); s=s2*shape(i0,lm,s2,f['f_s00']); 
        if tl: s=s*np.exp(Lf*np.where(z>0,kb*z,ka*z))
        return q3.black(F1,K,s,call)
    chk=price(0*lev,False); print('reproduces the current model: max diff',np.nanmax(np.abs(chk-p0)))
    M={'level':price(lev,False),'tilt+floor':floor(price(0*lev,True)),'level+tilt+floor':floor(price(lev,True))}; A=np.abs(lm/sa); tv=np.where(call,K>=F1,K<F1); exd=(f['f_exp0']//1440==f['f_t0']//1440); half=days[40]
    C={'near (<0.5 sd)':A<.5,'  expiry day':(A<.5)&exd,'  15-60 min':(A<.5)&(H<=60),'  2-8 h':(A<.5)&(H>=120)&(H<=480),'  16-48 h':(A<.5)&(H>=960),'  days 21-40':(A<.5)&(dd<half),'  days 41-60':(A<.5)&(dd>=half),'0.5-1.5 sd out':tv&(A>=.5)&(A<1.5),'1.5+ sd out':tv&(A>=1.5),'predicted under 1 pt':tv&(p0<1),'predicted 1-5 pt':tv&(p0>=1)&(p0<5),'all':A<99}
    for n,m in C.items():
        e0=np.abs(p0-act)[m]; b0=np.median(np.log(np.maximum(p0[m],.05)/act[m])); r=[n.ljust(22),'n %6d'%m.sum(),'now %.2f'%e0.mean(),'rel %.0f%% bias %+.2f'%(100*np.median(e0/act[m]),b0)]
        for k,p in M.items(): e=np.abs(p-act)[m]; per=[np.abs(p-act)[m&(dd==x)].mean()-np.abs(p0-act)[m&(dd==x)].mean() for x in np.unique(dd[m])]; r.append('| %s %.2f (%+.1f%%) rel %.0f%% bias %+.2f days %d/%d'%(k,e.mean(),100*(e.mean()/e0.mean()-1),100*np.median(e/act[m]),np.median(np.log(np.maximum(p[m],.05)/act[m])),sum(x<0 for x in per),len(per)))
        print(' '.join(r))
    c=lev_fit(10**9); t=tilt_fit(10**9); print('final: rhythm',dict(zip(KS,np.round(c[:len(KS)]-c[:len(KS)].mean(),4))),'fade',np.round(c[-2:],4),'tilt',np.round(t,4)); json.dump(dict(KS=KS,rhythm=[float(x) for x in c[:len(KS)]-c[:len(KS)].mean()],fade=[float(x) for x in c[-2:]],tilt=[float(x) for x in t]),open('v4.json','w'))
