"""v4 + gap + return of the smile's shape to the last settlement's, on real trades, walk-forward."""
from final6 import *
iS=np.load('iS.npy'); js=iS[q0]; sS=S.s0.to_numpy()[np.maximum(js,0)]; e24=lambda t: 1-np.exp(-t/240.)
def rat(i,z,s): return np.log(D.interp(i,z*s)/s)
def back_fit(d0,tl):
    m=(fd1<d0)&(js>=0); out=[]
    for zs,t in (((-2,-1.5,-1),tl[0]),((1,1.5,2),tl[1])):
        num=den=0
        for z in zs:
            k=np.where(m)[0]; a=rat(q0[k],z,s0[k]); b=rat(q1[k],z,s1[k]); c=rat(js[k],z,sS[k]); g=np.isfinite(a)&np.isfinite(b)&np.isfinite(c)
            for i_,s_ in ((q0[k],s0[k]),(q1[k],s1[k]),(js[k],sS[k])): g&=(z*s_>=xlo[i_])&(z*s_<=xhi[i_])
            y=np.clip(b-a-L[k]*z*t,-.4,.4)[g]; x=(np.clip(a-c,-.4,.4)*e24(h[k]))[g]; num+=(x*y).sum(); den+=(x*x).sum()
        out.append(num/den)
    return out
jf=iS[i0]; sSf=S.s0.to_numpy()[np.maximum(jf,0)]
if __name__=='__main__':
    kc=np.zeros(len(K)); kp=np.zeros(len(K)); co=[]
    for a in range(20,len(days),STEP):
        d0=days[a]; te=(dd>=d0)&(dd<(days[a+STEP] if a+STEP<len(days) else 10**9)); lev[te]=XF[te]@lev_fit(d0); t=tilt_fit(d0); ka[te],kb[te]=t; c=gap_fit(d0); shift[te]=G60[te]*c[1]+G960[te]*c[2]; b=back_fit(d0,t); kp[te],kc[te]=b; co.append(np.round(b,2))
    print('put/call return over time',[list(x) for x in co[::4]]); p0=f['p']
    def price(back,sh=shift):
        Fx=F1+sh; s2=sa*np.exp(lev); lm=np.log(K/Fx); zz=lm/s2; z=np.clip(zz,-3,3); s=s2*shape(i0,lm,s2,f['f_s00'])*np.exp(Lf*np.where(z>0,kb*z,ka*z))
        if back: zc=np.clip(zz,-2.5,2.5); x=np.log(D.interp(i0,zc*f['f_s00'])/f['f_s00'])-np.log(D.interp(np.maximum(jf,0),zc*sSf)/sSf); x=np.where((jf>=0)&np.isfinite(x),np.clip(x,-.3,.3),0); s=s*np.exp(np.where(zc>0,kc,kp)*e24(H)*x)
        return floor(q3.black(Fx,K,s,call))
    M={'v4+gap':price(False),'+shape':price(True)}; lm=np.log(K/F1); z_s=lm/sa; A=np.abs(z_s); tv=np.where(call,K>=F1,K<F1); half=days[40]
    for n,m in {'near <0.5 sd':A<.5,'near <1.5 sd':A<1.5,'calls 0.5-1.5':tv&call&(A>=.5)&(A<1.5),'calls 1.5+':tv&call&(A>=1.5),'puts 0.5-1.5':tv&~call&(A>=.5)&(A<1.5),'puts 1.5+':tv&~call&(A>=1.5),'calls .5+ h>=960':tv&call&(A>=.5)&(H>=960),'calls .5+ 2-8h':tv&call&(A>=.5)&(H>=120)&(H<=480),'days 21-40':dd<half,'days 41-60':dd>=half,'all':A<99}.items():
        e0=np.abs(p0-act)[m]; r=[n.ljust(17),'n %6d'%m.sum(),'v3 %.2f'%e0.mean()]; ref=np.abs(M['v4+gap']-act)
        for k,p in M.items(): e=np.abs(p-act)[m]; per=[(np.abs(p-act)-ref)[m&(dd==x)].mean() for x in np.unique(dd[m])]; r.append('| %s %.2f (%+.1f%%) rel %.1f%%'%(k,e.mean(),100*(e.mean()/e0.mean()-1),100*np.median(e/act[m]))+(' vs v4+gap: days better %d/%d'%(sum(x<0 for x in per),len(per)) if k=='+shape' else ''))
        print(' '.join(r))
    print('final',np.round(back_fit(10**9,tilt_fit(10**9)),3))
