'use strict';
const fs=require('fs'), M=require('./path.js'); const DIR=process.env.DIR||__dirname, days=fs.readdirSync(DIR).filter(f=>/^\d{8}\.json$/.test(f)).sort();
const D=days.map(f=>{ const d=JSON.parse(fs.readFileSync(DIR+'/'+f)); d.TX=t=>d.tx[Math.max(0,Math.min(d.tx.length-1,Math.floor(t)-d.t0))]; return d; });
const mean=a=>a.reduce((x,y)=>x+y,0)/a.length;
// everything a late opener could know at `to` (seconds after 13:00), from trades (the live page has quotes instead)
function prep(d,to){
  const T=d.TX(to), q={}, last={};
  for(const [e,k,c,t,p] of d.opt){ if(t>=to) break; if(t>=to-1500) (q[e]=q[e]||[]).push({k,c,p,t}); last[e+k+'_'+c]={e,k,c,p,t}; }
  const exps={}; let ivs=[];
  for(const e in q){ if(e===d.code) continue; const U=d.U[e], g=q[e]; if(U<.5||U>75||g.length<25) continue; let gap=0, s0=.35*Math.sqrt(U/365), sm=null;
    for(let it=0;it<4;it++){ const F=T+gap, a={}, b={}; const pts=g.map(o=>{ const s=sm?Math.max(.4*sm.s0,Math.min(3*sm.s0,sm.co[0]+sm.co[1]*Math.log(o.k/F)/sm.s0+sm.co[2]*Math.pow(Math.log(o.k/F)/sm.s0,2))):s0, d1=(Math.log(F/o.k)+.5*s*s)/s, de=M.cnd(d1)-(o.c?0:1); return {k:o.k,c:o.c,p:o.p+de*(T-d.TX(o.t))*.97}; });
      pts.forEach(o=>{ const z=o.c?a:b; (z[o.k]=z[o.k]||[]).push(o.p); }); const f=[]; for(const k in a) if(b[k]&&Math.abs(+k-F)<.05*F) f.push(+k+M.median(a[k])-M.median(b[k])); if(f.length>=3) gap=M.median(f)-T; const s=M.smile(pts,T+gap,sm?sm.s0:s0); if(!s){ sm=null; break; } sm=s; }
    if(sm){ exps[e]={F0:T+gap,s0:sm.s0,co:sm.co,U}; ivs.push(sm.s0/Math.sqrt(U/365)); } }
  // today's own series: last trades inside the window, and its total volatility now from the last minute's near-the-money trades
  const own=Object.values(last).filter(o=>o.e===d.code&&o.t>=0&&o.p>.5); let sE=null; const m=to/60, f=m>=1?d.par0(m):null; if(f!=null){ const z=[]; for(const [e,k,c,t,p] of d.opt){ if(t>=to) break; if(t<to-60||e!==d.code||(k>=f)!==!!c||Math.abs(k-f)>150||p<1) continue; const s=M.impl(p+(M.cnd(0)-(c?0:1))*0,f,k,c); if(s) z.push(s); } if(z.length>=3) sE=M.median(z); }
  return {own:sE?own:[],sE,T,exps,iv:ivs.length?M.median(ivs):.35,prints:Object.values(last).filter(o=>o.t>=-300&&exps[o.e])};
}
// parity of today's series per minute from trades, moved to the end of the minute with the future
function parity(d,m){ const t0=(m-1)*60, te=m*60, C={}, Q={}; for(const [e,k,c,t,p] of d.opt){ if(t>=te) break; if(t<t0||e!==d.code) continue; (c?C:Q)[k]=[p,t]; } const S=mean(d.X.slice((m-1)*12,m*12)), lf=(301-m*12)/301, z=[]; for(const k in C) if(Q[k]&&Math.abs(+k-S)<=350) z.push(+k+C[k][0]-Q[k][0]+lf*.97*(d.TX(te)-.5*(d.TX(C[k][1])+d.TX(Q[k][1])))); return z.length>=3?M.median(z):null; }
D.forEach(d=>{ d.par0=m=>parity(d,m); d.par={}; for(let m=1;m<=24;m++) d.par[m]=parity(d,m); d.pp={}; });
const P0={kx:.8,qv:.0015,rho:-.3,v0:.05,uv:5,g:-.08,bf:.97,a:.02,c:1.5,dmin:.08,ol:12,rt:2.5,qb:3.3,su:15,ru:.85,se:15.5,sd:25,rd:.985,rp:2,hard:0,odm:.2,oa:.015,oc:2,ov:.15};
function run(d,m0,ma,P,opt){ opt=opt||{}; const pp=d.pp[m0]||(d.pp[m0]=prep(d,m0*60)), n0=m0*12, n=n0+ma*12, par=[]; if(!opt.nopar) for(let m=m0+1;m<=m0+ma;m++) if(d.par[m]!=null) par.push({n:m*12,f:d.par[m]});
  const R=mean(d.X.slice(n0,n0+Math.min(12,ma*12))); const r=M.recover({n0,n,T:pp.T,R,iv:pp.iv,exps:pp.exps,prints:opt.noprint?[]:pp.prints,own:opt.own?pp.own:[],sE:pp.sE,fut:i=>d.TX((i+1)*5),X:i=>d.X[i],par,P}); const tr=mean(d.X.slice(0,n0)); return {e:(r.mean-tr)*n0/301,sd:r.sd*n0/301,used:r.used}; }
function old(d,m0,ma){ const h=m0*12; let num=0,den=0; for(let m=m0+1;m<=m0+ma;m++){ const f=d.par[m]; if(f==null) continue; const n=m*12, S=mean(d.X.slice((m-1)*12,n)), H=(301*f-d.X.slice(h,n).reduce((a,b)=>a+b,0)-(301-n)*S)/h, w=1/(Math.pow(301*1.5,2)+Math.pow((301-n)*12,2)); num+=w*H; den+=w; } const e=(den?num/den:mean(d.X.slice(h,h+ma*12)))-mean(d.X.slice(0,h)); return {e:e*h/301,sd:1}; }
module.exports={D,P0,run,old,mean,M,prep};
if(require.main===module){
  const S=[3,5,8,10,12,15,18,20,22];
  for(const ma of [1,3]){ console.log('minutes after opening:',ma);
    for(const m0 of S){ if(m0+ma>24) continue; const f=(g)=>{ const v=D.map(g); return mean(v.map(z=>Math.abs(z.e))).toFixed(1).padStart(5)+' (z '+Math.sqrt(mean(v.map(z=>z.e*z.e/z.sd/z.sd))).toFixed(2)+', max '+Math.max(...v.map(z=>Math.abs(z.e))).toFixed(0)+')'; };
      console.log('13:'+String(m0).padStart(2,'0'),' old',mean(D.map(d=>Math.abs(old(d,m0,ma).e))).toFixed(1).padStart(5),' all',f(d=>run(d,m0,ma,P0)),' hard parity',f(d=>run(d,m0,ma,Object.assign({},P0,{hard:1}))),' with own series',f(d=>run(d,m0,ma,P0,{own:1})),' prints used',mean(D.map(d=>run(d,m0,ma,P0).used)).toFixed(0)); } }
}
