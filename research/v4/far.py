"""Contracts 7 to 40 days from expiry, never used in any fit: do the v4 corrections help there too?"""
import sys, json, numpy as np, pandas as pd
B='/home/claude/data/bars_far'; LIB='/home/claude/data/work4'; sys.argv=['x',B,LIB]; sys.path.insert(0,LIB)
import wf3, q3, clock3, m3
D=wf3.D; S=wf3.S.reset_index(drop=True); fin=json.load(open(B+'/final3.json')); par=fin['par']; ck=D.clock(fin['prof'],**fin['CK']); V=json.load(open(B+'/v4.json')); f=m3.frame(D,ck); f['br10']=S['br1'].to_numpy()[f['i0']]; r=wf3.predict(f,par,ck); act=f['act']; K=f['K']; call=f['call'].astype(bool); H=f['h']; e_=lambda t:1-np.exp(-H/t)
S['U']=ck.remaining(S['t'].to_numpy(),S['exp'].to_numpy()); S['lv']=np.log(S['s0']/np.sqrt(S['U'])); S['ds']=0.; S['dg']=0.; S=S.sort_values(['sid','t'])
for sid,q in S.groupby('sid'):
    t=q.t.to_numpy(); m=t%1440; cl=np.where((m>=780)&(m<=825))[0]; tc=t[cl]; lv=q.lv.to_numpy(); bs=q.basis.to_numpy()
    for j,ix in enumerate(q.index):
        a=np.searchsorted(tc,t[j]-31)-1
        while a>=0 and (t[j]//1440==tc[a]//1440 and m[j]<=825): a-=1
        if a>=0 and t[j]-tc[a]<5*1440: S.loc[ix,'ds']=lv[j]-lv[cl[a]]; S.loc[ix,'dg']=bs[j]-bs[cl[a]]
S=S.sort_index(); ds=np.clip(S.ds.to_numpy()[f['i0']],-.35,.35); dg=np.clip(S.dg.to_numpy()[f['i0']],-150,150)
def ax(t): m=t%1440; return np.where((m>=525)&(m<=825),m-525,np.where(m>=900,m-500,m+940)).astype(float)
rh=np.interp(ax(f['t1']),V['KS'],V['rhythm'])-np.interp(ax(f['t0']),V['KS'],V['rhythm']); fd_=ds*(V['fade'][0]*e_(60)+V['fade'][1]*e_(960)); gp=dg*(V['gap'][0]*e_(60)+V['gap'][1]*e_(960)); L=np.clip(-np.log(np.maximum(r['frac'],1e-9)),0,2.5)
def price(a=0,b=0,g=0,tl=0,fl=0):
    F1=r['F1']+g*gp; s2=r['satm']*np.exp(a*rh+b*fd_); lm=np.log(K/F1); z=np.clip(lm/s2,-3,3); s=s2*D.interp(f['i0'],lm/(s2/f['s00']))/f['s00']*np.exp(tl*L*z*np.where(z>0,V['tilt'][1],V['tilt'][0])); p=q3.black(F1,K,s,call); return p+fl*.5*e_(30)*np.exp(-p/5)
z=np.abs(np.log(K/r['F1'])/r['satm']); ok=np.isfinite(price())&(act>0)&(f['i1']>=0)|np.isfinite(price())&(act>0); near=ok&(z<1); dd=f['t0']//1440; tte=(f['exp0']-f['t0'])/1440.
print('trades',ok.sum(),'near',near.sum(),'days to expiry',np.percentile(tte[ok],[5,50,95]).round(0),'sd of ds %.3f dg %.0f'%(np.std(ds),np.std(dg)))
M={'v3':price(),'rhythm':price(a=1),'rhythm half':price(a=.5),'fade':price(b=1),'fade half':price(b=.5),'gap':price(g=1),'gap half':price(g=.5),'tilt+floor':price(tl=1,fl=1),'all':price(1,1,1,1,1),'all half':price(.5,.5,.5,1,1),'gap+tilt+floor':price(0,0,1,1,1)}
for nm,m in (('near',near),('near, 7-15 days',near&(tte<15)),('near, 15-40 days',near&(tte>=15)),('near h<=240',near&(H<=240)),('near h>=480',near&(H>=480)),('out 1+ sd',ok&(z>=1))):
    e0=np.abs(M['v3']-act)[m].mean(); print(nm.ljust(18),'n',m.sum(),'v3 %.1f'%e0,' '.join('| %s %+.1f%%'%(k,100*(np.abs(v-act)[m].mean()/e0-1)) for k,v in list(M.items())[1:]))
per=lambda k: [np.abs(M[k]-act)[near&(dd==x)].mean()-np.abs(M['v3']-act)[near&(dd==x)].mean() for x in np.unique(dd[near])]
for k in ('rhythm','fade','gap','all','all half'): q=per(k); print(k,'days better %d/%d'%(sum(x<0 for x in q),len(q)))
print('--- fade the corrections out with days to expiry')
def pw(w,wg): 
    F1=r['F1']+wg*gp; s2=r['satm']*np.exp(w*(rh+fd_)); lm=np.log(K/F1); z=np.clip(lm/s2,-3,3); s=s2*D.interp(f['i0'],lm/(s2/f['s00']))/f['s00']*np.exp(L*z*np.where(z>0,V['tilt'][1],V['tilt'][0])); p=q3.black(F1,K,s,call); return p+.5*e_(30)*np.exp(-p/5)
for a,b in ((8,12),(8,16),(10,16),(12,20)):
    w=np.clip((b-tte)/(b-a),0,1); p=pw(w,w); print('full to day %d, none from day %d:'%(a,b),' '.join('%s %+.1f%%'%(nm,100*(np.abs(p-act)[m].mean()/np.abs(M['v3']-act)[m].mean()-1)) for nm,m in (('7-10 d',near&(tte<10)),('10-15 d',near&(tte>=10)&(tte<15)),('15-40 d',near&(tte>=15)),('all near',near),('out',ok&(z>=1)))))
