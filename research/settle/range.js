'use strict'; process.env.DIR='/home/claude/settle/js/all'; const {D,old,mean,Core}=require('./bt2.js'); const T=[1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24];
const wsum=(a,b)=>{ let s=0; for(let t=Math.floor(a);t<b;t++) s+=Core.weightAt(t)/60; return s; }; const q80=a=>{ const b=a.slice().sort((x,y)=>x-y), i=.8*(b.length-1), f=Math.floor(i); return b[f]+(b[Math.min(f+1,b.length-1)]-b[f])*(i-f); };
const R=[]; D.forEach((d,j)=>{ const day=Date.UTC(+d.d.slice(0,4),+d.d.slice(4,6)-1,+d.d.slice(6))/60000, fin=(d.X.reduce((a,b)=>a+b,0)+d.close)/301;
  for(const k of T){ const pp=d.pp[k]||(d.pp[k]=old.prep(d,k*60)), n=k*12, now=day+780+k, S=mean(d.X.slice(n-6,n)), proj=(d.X.slice(0,n).reduce((a,b)=>a+b,0)+(301-n)*S)/301, e=Object.values(pp.exps).filter(z=>z.U>.5).sort((a,b)=>a.U-b.U)[0]; let sN=null;
    if(e){ const ts=Math.round(day+780+e.U*1440), we=ts-5, ws=ts-30, un=wsum(now,ws)+wsum(ws,we)/3, r=(25-k)/25; sN=S*e.s0*Math.sqrt(r*r*wsum(now,day+805)/3/un); }
    R.push({j,d:d.d,k,e:proj-fin,S,sN,sE:pp.sE?pp.sE*S:null,set:!!d.code}); } });
const pr=(n,rows,f)=>{ const z=rows.map(r=>Math.abs(r.e)/f(r)); return n+' z80 '+q80(z).toFixed(2)+' rms '+Math.sqrt(mean(z.map(x=>x*x))).toFixed(2); };
const a=R.filter(r=>r.sN&&r.k<=22); console.log('next-series volatility, all 59 days'); for(const [n,g] of [['first 30 days',a.filter(r=>r.j<30)],['last 29 days',a.filter(r=>r.j>=30)],['settlement days',a.filter(r=>r.set)],['other days',a.filter(r=>!r.set)]]) console.log(pr(n.padEnd(18),g,r=>r.sN));
for(const [x,y] of [[1,4],[5,8],[9,12],[13,16],[17,20],[21,24]]){ const g=R.filter(r=>r.sN&&r.k>=x&&r.k<=y), h=R.filter(r=>r.sE&&r.k>=x&&r.k<=y); console.log('min',x+'-'+y,pr('next',g,r=>r.sN),'| own series',pr('',h,r=>r.sE),'n',h.length,' typical sd: next',mean(h.filter(r=>r.sN).map(r=>r.sN)).toFixed(1),'own',mean(h.map(r=>r.sE)).toFixed(1)); }
const h=R.filter(r=>r.sE&&r.k<=22); console.log('own series: '+pr('first 12',h.filter(r=>r.d<'20261112'),r=>r.sE)+'  '+pr('last 11',h.filter(r=>r.d>='20261112'),r=>r.sE));
require('fs').writeFileSync('/home/claude/settle/range.json',JSON.stringify(R));
