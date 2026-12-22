// The page's own code on the 23 settlement days. Usage: node bt2.js
'use strict';
const fs=require('fs'), vm=require('vm'), SRC='/home/claude/site/src/', par=JSON.parse(fs.readFileSync(SRC+'params.json'));
const X=vm.createContext({console,Math,Date,Float64Array}); vm.runInContext('var P='+JSON.stringify(par.P)+', CLOCK='+JSON.stringify(par.CLOCK)+';'+fs.readFileSync(SRC+'core.js')+fs.readFileSync(SRC+'path.js')+';this.Core=Core;this.Path=Path;',X); const Core=X.Core, Path=X.Path, old=require('./bt.js');
const D=old.D, mean=old.mean;
function run(d,m0,ma,Q,o2){ o2=o2||{}; const pp=d.pp[m0]||(d.pp[m0]=old.prep(d,m0*60)), n0=m0*12, n=n0+ma*12, T=[], Xs=[], pr=[]; if(!pp.pz) pp.pz=pp.prints.map(p=>({t:p.t,k:p.k,c:p.c,p:p.p,z:pp.exps[p.e]}));
  for(let i=0;i<n;i++){ const s=i>=n0; T.push(s?d.TX((i+1)*5):null); Xs.push(s?d.X[i]:null); } if(!o2.nopar) for(let m=m0+1;m<=m0+ma;m++) if(d.par[m]!=null) pr.push({n:m*12,f:d.par[m],r:2});
  const r=Path.recover({n,X:Xs,T,T0:pp.T,R:mean(d.X.slice(n0,n0+Math.min(12,ma*12))),iv:pp.iv,prints:pp.pz,own:o2.nopar?[]:pp.own.map(p=>({t:p.t,k:p.k,c:p.c,p:p.p,s:pp.sE,n:n0})),par:pr,P:Q}); const tr=mean(d.X.slice(0,n0)); return {e:(r.mean-tr)*n0/301,sd:r.sd*n0/301,used:r.used}; }
module.exports={D,run,old,mean,Core,Path};
if(require.main===module) for(const ma of [1,3]){ console.log('minutes after opening',ma); for(const m0 of [2,3,5,8,10,12,15,18,20,22]){ if(m0+ma>24) continue; const f=g=>{ const v=D.map(g), a=v.map(z=>Math.abs(z.e)); return mean(a).toFixed(1).padStart(5)+'  in 80% range '+(100*mean(v.map(z=>Math.abs(z.e)<=1.2816*z.sd?1:0))).toFixed(0)+'%  worst '+Math.max(...a).toFixed(0); }; console.log('13:'+String(m0).padStart(2,'0'),' old',mean(D.map(d=>Math.abs(old.old(d,m0,ma).e))).toFixed(1).padStart(5),'  new',f(d=>run(d,m0,ma)),'   no settlement today',f(d=>run(d,m0,ma,null,{nopar:1}))); } }
