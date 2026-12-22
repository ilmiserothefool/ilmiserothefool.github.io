from clk import *
z_=np.load(B+'/wf3.npz',allow_pickle=True); f={k:z_[k] for k in z_.files}; ok=np.isfinite(f['p'])&(f['f_act']>0)&(f['f_exp0']-f['f_t1']>=15); f={k:v[ok] for k,v in f.items()}; K=f['f_K']; F1=f['F1']; call=f['f_call']; act=f['f_act']; z=np.log(K/F1)/f['satm']; tv=np.where(call,K>=F1,K<F1); H=f['f_h']; tte=(f['f_exp0']-f['f_t1'])/60.; p=f['p']; days=np.unique(f['f_fd0']); half=days[len(days)//2]
print('median actual price by predicted price (out of the money), halves of the days')
for c,n in ((True,'calls'),(False,'puts')):
    for hl,hh in ((15,240),(480,2880)):
        for a,b in ((0,.1),(.1,.3),(.3,.6),(.6,1),(1,2),(2,4),(4,8),(8,16),(16,32),(32,64)):
            m=tv&(call==c)&(p>=a)&(p<b)&(H>=hl)&(H<=hh); m1=m&(f['f_fd0']<half); m2=m&(f['f_fd0']>=half)
            if m.sum()<200: continue
            print(n,'h %d-%d'%(hl,hh),'pred %.1f-%.1f'%(a,b),'n %6d'%m.sum(),'pred median %.2f'%np.median(p[m]),' actual median %.2f / %.2f'%(np.median(act[m1]) if m1.sum()>30 else np.nan,np.median(act[m2]) if m2.sum()>30 else np.nan),' mean pred %.2f actual %.2f'%(p[m].mean(),act[m].mean()))
