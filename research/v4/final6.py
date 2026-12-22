"""v4 plus the return of the futures gap to where it stood at the last settlement, on real trades, walk-forward."""
from final5 import *
PG=pd.read_pickle('pairs_g.pkl'); SG=pd.read_pickle('snaps_g.pkl'); QG=PG[ok].reset_index(drop=True); bd=np.nan_to_num(QG.bdS.to_numpy()); XG=np.column_stack([QG.dTX.to_numpy(),bd*e_(h,60),bd*e_(h,960)]); yG=QG.dF.to_numpy()
def gap_fit(d0):
    tr=fd1<d0; w=1/np.sqrt(np.maximum(h[tr],15)/60.); A=XG[tr]*w[:,None]; y=yG[tr]*w; hw=np.ones(len(y))
    for _ in range(4): G=(A*hw[:,None]).T@(A*hw[:,None]); c=np.linalg.solve(G+.02*np.diag(np.diag(G)+1e-9)*np.r_[0,1,1],(A*hw[:,None]).T@(y*hw)); r=y-A@c; s=1.4826*np.median(np.abs(r)); hw=np.sqrt(np.minimum(1,2*s/np.maximum(np.abs(r),1e-9)))
    return c
bF=np.clip(np.nan_to_num(SG.bdS.to_numpy()[i0]),-150,150); G60=bF*e_(H,60); G960=bF*e_(H,960); shift=np.zeros(len(K)); dTXf=f['f_tx1']-f['f_txr0']
if __name__=='__main__':
    co=[]
    for a in range(20,len(days),STEP):
        d0=days[a]; te=(dd>=d0)&(dd<(days[a+STEP] if a+STEP<len(days) else 10**9)); lev[te]=XF[te]@lev_fit(d0); ka[te],kb[te]=tilt_fit(d0); c=gap_fit(d0); co.append(np.round(c,3)); shift[te]=G60[te]*c[1]+G960[te]*c[2]
    print('coefficients over time',[list(x) for x in co[::4]]); p0=f['p']
    def price(l,tl,sh):
        Fx=F1+sh; s2=sa*np.exp(l); lm=np.log(K/Fx); z=np.clip(lm/s2,-3,3); s=s2*shape(i0,lm,s2,f['f_s00']); 
        if tl: s=s*np.exp(Lf*np.where(z>0,kb*z,ka*z))
        p=q3.black(Fx,K,s,call); return floor(p) if tl else p
    M={'v4':price(lev,True,0),'v4+gap':price(lev,True,shift),'gap only':price(0*lev,False,shift)}; lm=np.log(K/F1); A=np.abs(lm/sa); tv=np.where(call,K>=F1,K<F1); half=days[40]; exd=(f['f_exp0']//1440==f['f_t0']//1440)
    for n,m in {'near <0.5 sd':A<.5,'near <1.5 sd':A<1.5,'  expiry day':(A<1.5)&exd,'  15-60 min':(A<1.5)&(H<=60),'  2-8 h':(A<1.5)&(H>=120)&(H<=480),'  16-48 h':(A<1.5)&(H>=960),'  days 21-40':(A<1.5)&(dd<half),'  days 41-60':(A<1.5)&(dd>=half),'1.5+ sd out':tv&(A>=1.5),'all':A<99}.items():
        e0=np.abs(p0-act)[m]; r=[n.ljust(14),'n %6d'%m.sum(),'v3 %.2f'%e0.mean()]
        for k,p in M.items(): e=np.abs(p-act)[m]; per=[np.abs(p-act)[m&(dd==x)].mean()-np.abs(p0-act)[m&(dd==x)].mean() for x in np.unique(dd[m])]; r.append('| %s %.2f (%+.1f%%) days %d/%d diff %.2f se %.2f'%(k,e.mean(),100*(e.mean()/e0.mean()-1),sum(x<0 for x in per),len(per),np.mean(per),np.std(per)/np.sqrt(len(per))))
        print(' '.join(r))
    print('final gap coefficients',np.round(gap_fit(10**9),4),'typical size of the gap change %.0f points'%np.nanstd(SG.bdS))
