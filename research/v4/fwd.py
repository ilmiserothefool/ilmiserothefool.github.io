from clk import *
P=pd.read_pickle('pairs.pkl'); days=np.array(sorted(P.fd0.unique())); S=pd.read_pickle('snaps.pkl').sort_values(['sid','t'])
for n,mn in ((60,2),(240,4),(1440,8)):
    out=pd.Series(np.nan,index=S.index)
    for sid,q in S.groupby('sid'):
        t=q.t.to_numpy(); v=q.basis.to_numpy(); 
        for j in range(len(t)):
            a=np.searchsorted(t,t[j]-n)
            if j-a>=mn: out[q.index[j]]=v[j]-v[a:j].mean()
    S['bd%d'%n]=out
S=S.sort_index()
for n in (60,240,1440): P['bd%d'%n]=S['bd%d'%n].to_numpy()[P.i0.to_numpy()]
ok=(P.u.abs()<4)&np.isfinite(P.s01)&(P.exp-P.t1>=20); Q=P[ok].reset_index(drop=True); fd=Q.fd0.to_numpy(); fd1=Q.fd1.to_numpy(); h=Q.h.to_numpy(); half=days[30]; dT=Q.dTX.to_numpy(); dF=Q.dF.to_numpy(); e=dF-.966*dT; exd=((Q.exp//1440)==(Q.t0//1440)).to_numpy()
print('basis error of the forward (points), by horizon:',{H_:round(np.abs(e[h==H_]).mean(),1) for H_ in HS})
for k in ('bd60','bd240','bd1440'):
    r=[]
    for H_ in HS:
        c=[]
        for m in (fd<half,fd>=half): g=m&(h==H_)&np.isfinite(Q[k].to_numpy()); x=np.clip(Q[k].to_numpy()[g],-150,150); y=np.clip(e[g],-250,250); c.append('%+.2f'%np.polyfit(x,y,1)[0] if g.sum()>40 else 'nan')
        r.append('/'.join(c))
    print(k,'slope by horizon, halves',r)
# elasticity by horizon, direction, expiry day
for nm,m in (('all',h>0),('expiry day',exd),('not expiry day',~exd),('up',dT>0),('down',dT<0),('h<=60',h<=60),('h 120-480',(h>=120)&(h<=480)),('h>=960',h>=960)):
    print(nm.ljust(15),'elasticity halves',['%.3f'%((dF*dT)[m&g].sum()/(dT*dT)[m&g].sum()) for g in (fd<half,fd>=half)],'mean error %+.1f'%e[m].mean())
# near-the-money price error: where it comes from (own forward / own level replaced by the truth)
z_=np.load(B+'/wf3.npz',allow_pickle=True); f={k:z_[k] for k in z_.files}; k=np.isfinite(f['p'])&(f['f_exp0']-f['f_t1']>=15)&np.isfinite(f['f_F1a'])&np.isfinite(f['f_s01a']); f={a:b[k] for a,b in f.items()}; K=f['f_K']; c=f['f_call']; act=f['f_act']; z=np.abs(np.log(K/f['F1'])/f['satm']); near=z<.5
adj=f['f_tx1']-f['f_txr1a']; Fa=f['f_F1a']+.966*adj; r=f['s1']/f['satm']; mae=lambda p,m: np.abs(p-act)[m].mean()
print('near the money: as used %.2f, true forward %.2f, true level %.2f, both %.2f'%tuple(mae(q3.black(F_,K,s_*r,c),near) for F_,s_ in ((f['F1'],f['satm']),(Fa,f['satm']),(f['F1'],f['f_s01a']),(Fa,f['f_s01a']))))
