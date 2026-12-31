/* ==== SETTLE  running settlement average of the cash index ====
   The final settlement price of a TX/TXO series is the simple mean of 301 numbers: the index every five seconds from 13:00:05 to 13:25:00
   (300 values) and the closing index. Checked against 23 official settlement prices, all equal after rounding.
   Live values come from the exchange's push channel; after the close the stock exchange's own five-second file replaces them. */
var $=function(id){ return document.getElementById(id); };
function el(tag,cls,text){ var e=document.createElement(tag); if(cls) e.className=cls; if(text!=null) e.textContent=text; return e; }
var SVGNS='http://www.w3.org/2000/svg';
function sv(tag,attrs,text){ var e=document.createElementNS(SVGNS,tag); for(var k in attrs) e.setAttribute(k,attrs[k]); if(text!=null) e.textContent=text; return e; }
function put(node,txt){ if(node._t!==txt){ node._t=txt; node.textContent=txt; return true; } return false; }
function show(id,on){ $(id).hidden=!on; }
function f0(n){ return Math.round(n).toLocaleString('en-US'); }
function f1(n){ return n.toLocaleString('en-US',{minimumFractionDigits:1,maximumFractionDigits:1}); }
function f2(n){ return n.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}); }
function sgn(v,f){ return (v<0?'−':'+')+f(Math.abs(v)); }
function pad2(n){ return (n<10?'0':'')+n; }
function span(sec){ sec=Math.max(0,Math.round(sec)); var h=Math.floor(sec/3600), m=Math.floor(sec%3600/60), s=sec%60; return h?h+' 小時 '+m+' 分':m?m+' 分 '+pad2(s)+' 秒':s+' 秒'; }
var WD='日一二三四五六', NS=300, N=301, SPD=window.TXO_SPEED||1, T0=(window.TXO_T0||780)*60, T1=T0+1500, T2=T0+1800;     // seconds after midnight: 13:00, 13:25, 13:30 (tests may move the window)
function nowSec(){ return Date.now()/1000+28800; }                                             // Taipei wall clock, whatever the device's zone
function ymd(d){ var x=new Date(d*86400000); return x.getUTCFullYear()+pad2(x.getUTCMonth()+1)+pad2(x.getUTCDate()); }
function dayOf(s){ return Date.UTC(+s.slice(0,4),+s.slice(4,6)-1,+s.slice(6,8))/86400000; }
function md(d){ var x=new Date(d*86400000); return (x.getUTCMonth()+1)+'/'+x.getUTCDate()+'（'+WD[Core.dow(d)]+'）'; }
function clockOf(i){ var s=T0+5*(i+1); return Math.floor(s/3600)+':'+pad2(Math.floor(s%3600/60))+':'+pad2(s%60); }

/* ---------- one day of samples ---------- */
// s: index samples, f: the future at the same moments, p: what the options of today's series said at each step, q: trades found by a scan
function blank(date){ return {date:date,s:new Array(NS).fill(null),f:new Array(NS+60).fill(null),p:new Array(NS+60).fill(null),q:null,c:null,src:'live'}; }
function load(date){ try{ var o=JSON.parse(localStorage.getItem('txo.settle.'+date)||'null'); if(o&&o.date===date&&o.s&&o.s.length===NS){ if(!o.f){ var z=blank(date); o.f=z.f; o.p=z.p; o.q=null; } return o; } }catch(e){} return null; }
function store(o){ try{ localStorage.setItem('txo.settle.'+o.date,JSON.stringify(o)); for(var i=localStorage.length-1;i>=0;i--){ var k=localStorage.key(i); if(/^txo\.settle\.\d{8}$/.test(k)&&dayOf(k.slice(11))<dayOf(o.date)-12) localStorage.removeItem(k); } }catch(e){} }
// Short holes are filled along a straight line between their neighbours. What was never seen (the start, or holes over two minutes when
// `far` is set) stays unknown; H, when given, is the mean of those unknown values as recovered by path.js.
function calc(D,upto,S,H,far){
  var last=-1, i, j, x=new Array(NS).fill(null), gaps=0, u=0, sum=0, known=0, first=-1;
  for(i=0;i<upto;i++) if(D.s[i]!=null){ if(first<0) first=i; if(last>=0&&i-last>1){ if(far&&i-last>24) u+=i-last-1; else for(j=last+1;j<i;j++){ x[j]=D.s[last]+(D.s[i]-D.s[last])*(j-last)/(i-last); gaps++; } } x[i]=D.s[i]; last=i; }
  if(first<0) return {n:0,head:upto,u:upto,gaps:0,x:x,avg:null,seen:0,proj:null,left:N-upto};
  u+=first; if(S!=null) for(j=last+1;j<upto;j++){ x[j]=S; gaps++; } else u+=upto-last-1;
  for(i=0;i<upto;i++) if(x[i]!=null){ sum+=x[i]; known++; }
  var done=D.c!=null&&upto===NS, left=N-upto-(done?1:0), fill=H!=null?H:sum/known, all=u*fill+sum+(done?D.c:0);
  return {n:known,head:first,u:u,gaps:gaps,x:x,seen:sum,sum:all,left:left,done:done,avg:u&&H==null?sum/known:all/(upto+(done?1:0)),proj:left?(S!=null?(all+left*S)/N:null):all/N,H:u?fill:null};
}
// The unseen mean and its standard error, computed once per five-second step (see path.js).
function recover(upto,n){
  var D=L.D, q=D.q; if(!q||D.src==='twse') return null; var R=calc(D,upto,L.S,null,true); if(!R.u||!R.n) return null;
  var key=[D.date,upto,n,R.u,q.p.length].join(); if(L.H&&L.H.key===key) return L.H.v!=null?L.H:null;
  var par=[], i; for(i=0;i<n;i++) if(D.p[i]!=null) par.push({n:i+1,f:D.p[i]});
  var r=Path.recover({n:n,X:R.x,T:D.f,T0:q.T0,R:q.R,iv:q.iv,prints:q.p.map(function(a){ return {t:a[0],k:a[1],c:a[2],p:a[3],z:q.z[a[4]]}; }),own:q.o.map(function(a){ return {t:a[0],k:a[1],c:a[2],p:a[3],s:a[4],n:a[5]}; }),par:par}), good=r&&r.u===R.u&&Math.abs(r.mean/L.S-1)<0.05;
  L.H={key:key,v:good?r.mean:null,sd:good?r.sd:null,used:r?r.used:0}; return good?L.H:null;
}

/* ---------- state ---------- */
var L={day:0,D:null,H:null,scan:null,scanU:0,scanAt:0,S:null,sec:-1,front:null,tx:null,list:[],c:null,ks:[],est:null,stage:0,subAt:0,prev:null,opened:Date.now(),wake:true,tw:{}};
try{ L.wake=localStorage.getItem('txo.settle.wake')!=='0'; }catch(e){}
function subscribe(){
  var now=Math.floor(nowSec()/60), a=['TXF-S'].concat(Market.futures(now).filter(function(s){ return s!=='TXF-S'&&s!=='TAIWANVIX'; }));
  if(L.stage===1) a=a.concat(Market.probes(now,Math.round(L.tx/500)*500,L.front.night));
  if(L.stage>=2){ a=a.concat(Market.chain(L.c,L.ks,L.front.night)); if(L.nx) a=a.concat(Market.chain(L.nx.c,L.nx.ks,L.front.night)); }
  if(L.stage===3) L.scan.forEach(function(x){ a=a.concat(Market.chain(x.c,x.ks,false)); });
  Feed.subscribe(a.filter(function(s,i){ return a.indexOf(s)===i; })); L.subAt=Date.now();
}
Feed.on.quote=function(r,ch){
  if(!ch||r.sym!=='TXF-S'||r.l==null||!r.t||!r.d||!/^\d{6}$/.test(r.t)) return;
  var day=dayOf(r.d), sec=(+r.t.slice(0,2))*3600+(+r.t.slice(2,4))*60+(+r.t.slice(4)); if(day!==Math.floor(nowSec()/86400)) return;
  L.S=r.l; L.sec=sec; L.at=Date.now(); var D=today();
  if(D.src==='twse') return;
  var i=Math.round((sec-T0)/5)-1, fx=sec>T0&&later(); if(fx&&i<NS+60) D.f[i]=Market.mid(fx);
  if(sec>T0&&i>=0&&i<NS&&sec<=T1){ D.s[i]=r.l; L.save=true; }
  if(sec>T1&&sec<T2&&D.s[NS-1]==null){ D.s[NS-1]=r.l; L.save=true; }                        // from 13:25:05 to 13:29:55 the index stands still
  if(sec>=T2&&(D.c!==r.l)){ D.c=r.l; L.save=true; }                                       // the close; a delayed close simply overwrites it
  L.dirty=true;
};
Feed.on.state=function(){ L.dirty=true; };
function today(){ var d=Math.floor(nowSec()/86400); if(L.day!==d||!L.D){ L.day=d; L.D=load(ymd(d))||blank(ymd(d)); L.S=null; L.sec=-1; L.est=null; L.H=null; L.scanU=0; } return L.D; }
function steps(max){ return L.sec<0?0:Math.min(Math.max(Math.floor((L.sec-T0)/5),0),max||NS); }
// The future that goes with the index: the nearest month that does not settle today.
function later(){ var now=Math.floor(nowSec()/60); for(var i=0;i<3;i++){ var r=Feed.get(Market.fut(Market.ym(now,i),false)); if(r&&r.exp&&dayOf(r.exp)>L.day&&Market.mid(r)!=null) return r; } return null; }

/* ---------- what the options of the series that settles next say ---------- */
function options(){
  var now=Math.floor(nowSec()/60), f=Market.front(now), tx=f&&Market.mid(f.r); if(tx==null) return; var flip=L.front&&L.front.night!==f.night; L.front=f; L.tx=tx;
  if(L.stage===0){ L.stage=1; subscribe(); return; }
  var list=Market.contracts(L.day*1440); if(list.length) L.list=list;                       // from midnight, so that today's series stays listed after 13:30
  var c=list.filter(function(x){ return x.ts>now; })[0]; if(!c){ if(L.stage===1&&(Date.now()-L.subAt)/SPD>6000) subscribe(); return; }
  if((L.stage===1&&(Date.now()-Math.max(L.subAt,Feed.st.lastSnap))/SPD>300)||(L.stage===2&&(flip||c.id!==L.c.id||Math.abs(tx/L.center-1)>0.012))){ L.center=tx; L.c=c; L.ks=Market.strikes(c,tx,0.018); var y=list.filter(function(x){ return Math.floor(x.ts/1440)>L.day&&x.ts-now>720; })[0], k0=Math.round(tx/100)*100; L.nx=y?{c:y,ks:[-4,-3,-2,-1,0,1,2,3,4].map(function(j){ return k0+100*j; }),s:null}:null; L.stage=2; L.est=null; subscribe(); return; }
  if(L.stage===3){ if((Date.now()-Math.max(L.subAt,Feed.st.lastSnap))/SPD>700&&Feed.st.lastSnap>L.subAt||(Date.now()-L.subAt)/SPD>12000){ collect(now); L.stage=2; subscribe(); } return; }
  if(L.stage!==2) return;
  // Close to settlement the far side is worth a few tenths and often has no bid. For parity only the width in points matters, so take any quote up to 15 wide.
  var rows=[]; function mid(q){ return q&&q.a!=null&&q.a-(q.b||0)<=15?{v:(q.a+(q.b||0))/2,w:Math.max(q.a-(q.b||0),0.1)}:null; }
  L.ks.forEach(function(k){ var a=mid(Feed.get(Market.opt(c.pre,k,c.p,'c',f.night))), b=mid(Feed.get(Market.opt(c.pre,k,c.p,'p',f.night))); if(a&&b) rows.push({k:k,c:a.v,p:b.v,wc:a.w,wp:b.w}); });
  if(rows.length>=4){ var e=Core.parity(rows); if(e&&Math.abs(e/tx-1)<0.04) L.est={v:e,id:c.id,label:c.label,today:Math.floor(c.ts/1440)===L.day,at:Date.now()}; }
  if(L.nx){ var nr=Market.rows(L.nx.c,L.nx.ks,f.night,null), nf=Core.parity(nr), g=[]; if(nf&&Math.abs(nf/tx-1)<0.04){ nr.forEach(function(r){ if(Math.abs(r.k-nf)>250) return; var up=r.k>=nf, v=Core.impliedS(up?r.c:r.p,nf,r.k,up?'c':'p'); if(v) g.push(v); }); if(g.length>=3) L.nx.s=Core.median(g); } }
  var D=L.D, n=steps(NS+59); if(!L.est||D.src==='twse'||L.S==null||L.sec<=T0) return;
  if(L.est.today&&n>0&&Date.now()-L.est.at<1500){ if(D.p[n-1]==null) L.save=true; D.p[n-1]=+L.est.v.toFixed(2); }
  // Something is missing: look once at the last trades of every other series that is still alive.
  if(L.sec<T2&&(Date.now()-L.scanAt)/SPD>15000){ var R=calc(D,steps(),L.S,null,true); if(R.u&&R.u!==L.scanU&&R.n){ L.scanU=R.u; L.scanAt=Date.now(); L.scan=L.list.filter(function(x){ return Math.floor(x.ts/1440)>L.day&&x.ts-now<46*1440; }).slice(0,7).map(function(x){ var U=(x.ts-now)/1440, h=Math.min(Math.max(0.045*Math.sqrt(U),0.035),0.13); return {c:x,U:U,ks:grid(tx,h)}; }); if(Math.floor(c.ts/1440)===L.day) L.scan.push({c:c,own:true,ks:grid(tx,0.045)}); L.stage=3; subscribe(); } }
}
// Half-width of the range that holds the final average eight times out of ten: what the options say the index may still do (the variance clock
// spreads it over the time left), the bounce of a single index value, and what is not known about unseen samples. Checked on 59 days.
function half(R,Z){
  if(!L.nx||!L.nx.s||L.S==null||!R.left) return null; var t=L.day*1440+Math.min(L.sec,T1)/60+780-T0/60, a=Core.openVar(t,L.day*1440+810)/Core.openVar(t,L.nx.c.ts), n=15*R.left/N, h=Z?1.2816*Z.sd*R.u/N:0;
  return Math.sqrt(1.21*L.S*L.S*L.nx.s*L.nx.s*a+n*n+h*h);
}
function grid(tx,h){ var out=[], k; for(k=Math.ceil(tx*(1-h)/50)*50;k<=tx*(1+h);k+=50) if(k%100===0||Math.abs(k/tx-1)<0.03) out.push(k); return out; }
// Turn the snapshots of a scan into dated trades: price, second, and the smile their series has now.
function collect(now){
  var D=L.D, fx=later(), T=fx&&Market.mid(fx), q=D.q||{T0:T,R:L.S,iv:0.35,z:[],p:[],o:[]}, have={}, iv=[]; if(T==null||L.S==null) return;
  q.p.concat(q.o).forEach(function(a){ have[a.slice(0,4).join()]=1; });
  function sec(r){ return r&&r.l!=null&&r.d===D.date&&/^\d{6}$/.test(r.t||'')?(+r.t.slice(0,2))*3600+(+r.t.slice(2,4))*60+(+r.t.slice(4))-T0:null; }
  L.scan.forEach(function(x){
    var rows=Market.rows(x.c,x.ks,false,null), F, sm, zi, g=[];
    if(x.own){
      if(!L.est) return; F=L.est.v; rows.forEach(function(r){ if(Math.abs(r.k-F)>150) return; var cc=r.k>=F, s=Core.impliedS(cc?r.c:r.p,F,r.k,cc?'c':'p'); if(s) g.push(s); }); if(g.length<3) return; sm=Core.median(g);
      rows.forEach(function(r){ [[r.qc,1],[r.qp,0]].forEach(function(y){ var t=sec(y[0]); if(t!=null&&t>0&&y[0].l>0.5){ var a=[t,r.k,y[1],y[0].l]; if(!have[a.join()]) q.o.push(a.concat([+sm.toFixed(6),steps()])); } }); }); return;
    }
    F=Core.parity(rows.filter(function(r){ return r.c!=null&&r.p!=null; })); if(!F||Math.abs(F/T-1)>0.05) return;
    rows.forEach(function(r){ if(r.c!=null) g.push({k:r.k,c:1,p:r.c}); if(r.p!=null) g.push({k:r.k,c:0,p:r.p}); }); sm=Path.smile(g,F,0.35*Math.sqrt(x.U/365)); if(!sm) return;
    iv.push(sm.s0/Math.sqrt(x.U/365)); zi=q.z.length; q.z.push({F0:+F.toFixed(2),s0:+sm.s0.toFixed(6),co:sm.co.map(function(v){ return +v.toFixed(7); }),U:+x.U.toFixed(3),x0:+(T-q.T0).toFixed(2)});
    rows.forEach(function(r){ [[r.qc,1],[r.qp,0]].forEach(function(y){ var t=sec(y[0]); if(t!=null&&t>=-300){ var a=[t,r.k,y[1],y[0].l]; if(!have[a.join()]) q.p.push(a.concat([zi])); } }); });
  });
  if(iv.length) q.iv=+Core.median(iv).toFixed(4); if(q.p.length>=20){ D.q=q; L.H=null; L.save=true; } else L.scanU=0;                 // hardly anything arrived: look again
}

/* ---------- the stock exchange's own file, once it is out ---------- */
function twse(day,cb){
  var k=ymd(day), t=L.tw[k]; if(t&&(t.busy||Date.now()-t.at<150000*(t.fails>4?4:1))) return; t=L.tw[k]={busy:true,at:Date.now(),fails:t?t.fails:0};
  fetch((window.TXO_TWSE||'https://www.twse.com.tw/exchangeReport/MI_5MINS_INDEX?response=json&date=')+k,{credentials:'omit',referrerPolicy:'no-referrer'}).then(function(r){ return r.json(); }).then(function(j){
    if(j.stat!=='OK'||!j.data||j.date!==k) throw new Error('not out yet');
    var o=blank(k), n=0; j.data.forEach(function(r){ var p=r[0].split(':'), s=p[0]*3600+p[1]*60+(+p[2]), v=parseFloat(r[1].replace(/,/g,'')), i=(s-T0)/5-1; if(!(v>0)) return; if(i>=0&&i<NS&&i%1===0){ o.s[i]=v; n++; } if(s>=T2) o.c=v; });
    if(n<NS||o.c==null) throw new Error('incomplete'); o.src='twse'; t.busy=false; store(o); cb(o);
  }).catch(function(e){ t.err=String(e&&e.message||e); t.busy=false; t.fails++; L.dirty=true; });
}
function prevDay(d){ do d--; while(!Core.isTday(d)); return d; }
function files(){
  var s=nowSec(), d=L.day, m=s-d*86400, D=today();
  if(Core.isTday(d)&&m>T2+90&&D.src!=='twse'&&m<20*3600) twse(d,function(o){ L.D=o; L.dirty=true; });
  if(L.pday!==d){ L.pday=d; L.prev=null; L.pd=prevDay(d); }
  if(!L.prev){ var o=load(ymd(L.pd)); if(o&&o.src==='twse'){ L.prev=o; return; } var t=L.tw[ymd(L.pd)]; if(t&&!t.busy&&t.fails>=2&&d-L.pd<9){ L.pd=prevDay(L.pd); return; }   // an unscheduled closure has no file: go one day further back
    twse(L.pd,function(o){ L.prev=o; }); }
}

/* ---------- chart: index and running mean ---------- */
function Chart(box){
  var holder=box.querySelector('.curve'), tip=box.querySelector('.tip'), G=null, cur=-1;
  function mark(i){
    if(!G) return; i=Math.min(Math.max(i,G.i0),G.i1); while(i<G.i1&&G.x[i]==null) i++; cur=i; var p=G.x[i], x=G.X(i); G.cross.setAttribute('x1',x); G.cross.setAttribute('x2',x); G.cross.setAttribute('visibility','visible');
    [[G.d1,p],[G.d2,G.m[i]]].forEach(function(z){ if(z[1]==null) return; z[0].setAttribute('cx',x); z[0].setAttribute('cy',G.Y(z[1])); z[0].setAttribute('visibility','visible'); });
    tip.textContent=''; tip.appendChild(el('div','thead',clockOf(i))); [['',f2(p),'加權指數'],['k2',f2(G.m[i]),'到這時的平均']].forEach(function(z){ var r=el('div','trow'); r.appendChild(el('span','key'+(z[0]?' '+z[0]:''))); r.appendChild(el('b',null,z[1])); r.appendChild(document.createTextNode(z[2])); tip.appendChild(r); });
    tip.hidden=false; var w=tip.offsetWidth, bx=holder.offsetLeft+x; tip.style.left=Math.round(bx+12+w>box.clientWidth?bx-12-w:bx+12)+'px'; tip.style.top=(holder.offsetTop+8)+'px';
  }
  function hide(){ cur=-1; tip.hidden=true; if(G) [G.cross,G.d1,G.d2].forEach(function(e){ e.setAttribute('visibility','hidden'); }); }
  function at(e){ if(!G) return; var r=holder.getBoundingClientRect(); mark(Math.round((e.clientX-r.left-G.l)/(G.w-G.l-G.r)*360-1)); }
  holder.addEventListener('pointermove',at); holder.addEventListener('pointerdown',at); holder.addEventListener('pointerleave',hide); holder.addEventListener('blur',hide);
  holder.addEventListener('keydown',function(e){ if(e.key==='ArrowLeft'||e.key==='ArrowRight'){ e.preventDefault(); mark((cur<0?G?G.i1:0:cur)+(e.key==='ArrowLeft'?-6:6)); } else if(e.key==='Escape') hide(); });
  this.draw=function(D,R,upto){
    var W=Math.max(Math.round(holder.clientWidth||320),240), H=190, l=52, r=14, t=10, b=24, x=R.x, i, i0=-1, i1=-1, m=new Array(NS).fill(null), sum=0, n=0, lo=1e9, hi=-1e9; holder.textContent=''; G=null;
    for(i=0;i<upto;i++) if(x[i]==null){ if(R.H!=null&&R.rec){ sum+=R.H; n++; } } else { if(i0<0) i0=i; i1=i; sum+=x[i]; n++; m[i]=sum/n; lo=Math.min(lo,x[i],m[i]); hi=Math.max(hi,x[i],m[i]); } if(i0<0) return;
    if(D.c!=null){ lo=Math.min(lo,D.c); hi=Math.max(hi,D.c); } var c=(lo+hi)/2, sp=Math.max(hi-lo,20)*1.08, st=[5,10,20,50,100,200,500,1000,2000].filter(function(s){ return sp/s<=4.6; })[0]||5000, y0=Math.floor((c-sp/2)/st)*st, y1=Math.ceil((c+sp/2)/st)*st;
    function X(i){ return l+(i+1)/360*(W-l-r); } function Y(v){ return t+(1-(v-y0)/(y1-y0))*(H-t-b); }
    var g=sv('svg',{viewBox:'0 0 '+W+' '+H,width:W,height:H,'aria-hidden':'true'}), v; for(v=y0;v<=y1+1e-9;v+=st){ g.appendChild(sv('line',{x1:l,x2:W-r,y1:Y(v),y2:Y(v),stroke:'var(--grid)','stroke-width':1})); g.appendChild(sv('text',{x:l-6,y:Y(v)+4,'text-anchor':'end'},f0(v))); }
    [0,10,20,30].forEach(function(q){ g.appendChild(sv('text',{x:X(q*12-1),y:H-7,'text-anchor':q===0?'start':q===30?'end':'middle'},'13:'+pad2(q))); }); g.appendChild(sv('line',{x1:X(NS-1),x2:X(NS-1),y1:t,y2:H-b,stroke:'var(--line-strong)','stroke-width':1})); g.appendChild(sv('text',{x:X(NS-1)-4,y:t+9,'text-anchor':'end'},'13:25'));
    function path(a){ var s='', on=false; for(var i=i0;i<=i1;i++) if(a[i]!=null){ s+=(on?'L':'M')+X(i).toFixed(1)+' '+Y(a[i]).toFixed(1); on=true; } else on=false; return s; }
    g.appendChild(sv('path',{d:path(x),fill:'none',stroke:'var(--s1)','stroke-width':1.5,'stroke-linejoin':'round'})); g.appendChild(sv('path',{d:path(m),fill:'none',stroke:'var(--s2)','stroke-width':2.5,'stroke-linejoin':'round','stroke-linecap':'round'}));
    if(D.c!=null) g.appendChild(sv('circle',{cx:X(359),cy:Y(D.c),r:4,fill:'var(--s1)',stroke:'var(--surface)','stroke-width':2}));
    var cross=sv('line',{y1:t,y2:H-b,stroke:'var(--ink-2)','stroke-width':1,visibility:'hidden'}), d1=sv('circle',{r:4,fill:'var(--s1)',stroke:'var(--surface)','stroke-width':2,visibility:'hidden'}), d2=sv('circle',{r:4,fill:'var(--s2)',stroke:'var(--surface)','stroke-width':2,visibility:'hidden'}); [cross,d1,d2].forEach(function(e){ g.appendChild(e); });
    holder.appendChild(g); holder.setAttribute('aria-label','加權指數和平均的走勢，目前平均 '+f2(m[i1])); G={x:x,m:m,X:X,Y:Y,l:l,r:r,w:W,i0:i0,i1:i1,cross:cross,d1:d1,d2:d2}; if(cur>=0) mark(cur);
  };
}
var chNow=new Chart($('vizNow')), chPrev=new Chart($('vizPrev'));

/* ---------- paint ---------- */
function paint(){
  var s=nowSec(), D=today(), d=L.day, m=s-d*86400, td=Core.isTday(d), full=D.src==='twse'||(D.c!=null&&L.sec<0), upto=full?NS:Math.min(Math.max(Math.floor((L.sec-T0)/5),0),NS);
  if(!full&&L.sec<0&&m>T1) upto=NS;
  var phase=!td?'off':m<T0?'pre':D.c!=null||D.src==='twse'?'done':m<T1+4?'run':m<T2+300?'wait':'done', Z=phase==='pre'||phase==='off'||!upto?null:recover(upto,upto<NS?upto:Math.max(NS,steps(NS+60))), H=Z&&Z.v, R=calc(D,upto,L.S,H,H!=null), have=R.n>0;
  var mine=L.list.filter(function(c){ return Math.floor(c.ts/1440)===d; })[0], next=L.list.filter(function(c){ return Math.floor(c.ts/1440)>d; })[0], est=L.est&&(Date.now()-L.est.at)/SPD<20000?L.est:null;
  put($('ttl'),mine?'今天結算：'+mine.label.split(' ')[0]:td?'今天沒有契約結算':'今天休市');
  put($('sub'),mine?'最後結算價用今天 13:00 到收盤的加權指數平均。':(td?'照同樣算法試算給你看。':'')+(next?'下一次結算是 '+next.name+'，'+md(Math.floor(next.ts/1440))+'。':''));
  // from 13:25:05 the exchange sends no index until the close, which came at 13:33:21 on 12/22
  var live=$('live'), st=Feed.st, age=L.at?(Date.now()-L.at)/SPD/1000:1e9, spot=td&&m>=540*60&&m<T2+240, auction=spot&&m>T1+4&&st.state==='open'; live.dataset.s=!spot||auction?'off':st.state!=='open'?'bad':age>13?'bad':'on';
  put($('liveTxt'),!spot?'股市休市中':auction?(D.c!=null?'已收盤':'收盤撮合中'):st.state==='connecting'?'連線中':st.state!=='open'?'斷線重連中':age>13&&age<1e6?'交易所停了 '+Math.round(age)+' 秒':'即時 每 5 秒');
  // the two big numbers
  // recovered: the unseen part comes from path.js, which also says how far off it may be (eight times out of ten)
  var exact=R.u===0, rec=!exact&&H!=null, wd=rec?1.2816*Z.sd*R.u:0, eA=Math.max(1,Math.round(wd/(upto+(R.done?1:0)))), eP=Math.max(1,Math.round(wd/N)), useEst=!exact&&!rec&&est&&est.today&&phase==='run', ap=rec?'約 ':'', big1, lab1, big2, lab2, note='';
  if(phase==='run'||phase==='wait'||(phase==='done'&&have)){
    if(R.done){ lab1=exact||rec?'最後平均':'收到的部分平均'; big1=rec?ap+f0(R.avg):f2(R.avg); lab2=exact||rec?(mine?'最後結算價':'照規則取整數'):'粗估'; big2=ap+f0(R.proj); }
    else { lab1=exact||rec||!have?'到目前的平均':'收到的部分平均'; big1=have?rec?ap+f0(R.avg):f2(R.avg):'—'; lab2=useEst?'選擇權估的結算價':phase==='wait'?'結算價幾乎確定是':'指數停在這裡的話，結算價'; big2=useEst?f1(est.v):R.proj!=null?rec?ap+f0(R.proj):f1(R.proj):'—'; }
  }else{ lab1='加權指數現在'; big1=L.S!=null?f2(L.S):'—'; lab2=est?est.label.split(' ')[0]+' 選擇權估的結算價':'選擇權估的結算價'; big2=est?f1(est.v):'—'; }
  var hw=phase==='run'&&have&&(exact||rec)?half(R,Z):null; put($('r2'),hw!=null?'八成機會在 '+f0(R.proj-hw)+'～'+f0(R.proj+hw):''); show('r2',hw!=null);
  R.rec=rec; put($('l1'),lab1); put($('b1'),big1); put($('l2'),lab2); put($('b2'),big2);
  if(phase==='pre') note='13:00:05 開始收第一筆，還有 '+span(T0+5-m)+'。'+(mine?'不用一直開著，晚點打開也行，沒看到的部分會推算補上。':'今天沒有結算，想看完整過程要在 13:00 前打開。');
  else if(phase==='run'&&!have) note='正在等 13:00:05 的第一筆指數。';
  else if(phase==='run') note=(exact?'已收 ':'進行到第 ')+upto+'／301 筆，13:25 前還有 '+span(T1-m)+'。';
  else if(phase==='wait') note='300 筆都過了，只等收盤指數，大約 13:33 送到。它只占 301 分之 1，就算差 100 點，結算價也只差約 0.3 點。';
  else if(phase==='done'&&D.src==='twse') note='用證交所公布的完整 301 筆計算。'+(mine?'官方數字以期交所公告為準。':'');
  else if(phase==='done'&&have) note=(exact&&!R.gaps?'301 筆收齊。':'')+'證交所公布完整資料後會自動換上再確認一次。';
  else if(phase==='done') note='今天 13:00 到 13:30 沒有開著這頁。證交所公布完整資料後會自動補上。';
  put($('note'),note); show('note',!!note);
  var w=''; if(have&&D.src!=='twse'&&phase!=='pre'){ if(R.u) w='有 '+R.u+' 筆沒收到，'+(rec?'已用選擇權的成交紀錄推回來。八成機會，平均差在 '+eA+' 點內，結算價差在 '+eP+' 點內。':useEst?'右邊先用選擇權估的結算價，左邊只算收到的部分。正在補算。':'先當成和收到的平均一樣，結算價只能粗估。'); if(R.gaps) w+=(w?' ':'')+'中間有 '+R.gaps+' 筆沒收到（多半是交易所停頓），用前後兩筆補。'; } put($('warn'),w); show('warn',!!w);
  // progress and tiles
  var run=phase==='run'||phase==='wait'; show('prog',run); if(run) $('bar').style.width=(100*upto/N).toFixed(1)+'%';
  show('tiles',run||phase==='pre'); put($('t1'),L.S!=null?f2(L.S):'—'); put($('t2'),Math.round(100*upto/N)+'%'); put($('t3'),run?(10*R.left/N).toFixed(1)+' 點':'—'); put($('t4L'),est?est.label.split(' ')[0]+' 選擇權估':'選擇權估'); put($('t4'),est?f1(est.v):'—'); show('tA',run); show('tB',run); show('tC',run); show('tD',run);
  if(phase==='pre') show('tiles',false);
  // what the rest of the time would have to look like
  var need=phase==='run'&&have&&(exact||rec)&&L.S!=null; show('needBox',need); if(need) paintNeed(R);
  show('vizNow',have&&phase!=='pre'); if(have&&phase!=='pre') chNow.draw(D,R,upto);
  var p=L.prev; show('prevBox',!!p&&(!have||phase==='pre'||phase==='off')); if(p&&!$('prevBox').hidden){ var q=calc(p,NS,null); put($('prevT'),'上一個交易日 '+md(dayOf(p.date))); put($('prevV'),f2(q.avg)); put($('prevC'),f2(p.c)); put($('prevD'),sgn(q.avg-p.c,f1)+' 點'); if(paint.p!==p.date+$('vizPrev').clientWidth){ paint.p=p.date+$('vizPrev').clientWidth; chPrev.draw(p,q,NS); } }
  if(!p){ show('prevWait',phase==='pre'||phase==='off'); } else show('prevWait',false);
}
function paintNeed(R){
  var step=R.left>60?50:R.left>12?20:10, b=$('needBody'), base=Math.round(R.proj/step)*step, rows=[]; for(var i=3;i>=-3;i--) rows.push(base+i*step);
  if(b.children.length!==rows.length){ b.textContent=''; rows.forEach(function(){ var tr=el('tr'); for(var j=0;j<3;j++) tr.appendChild(el('td')); b.appendChild(tr); }); }
  rows.forEach(function(k,j){ var tr=b.children[j], a=(k*N-R.sum)/R.left, dv=a-L.S; put(tr.children[0],f0(k)); put(tr.children[1],f0(a)); put(tr.children[2],sgn(dv,f0)); tr.className=k===base?'cur':''; });
}

/* ---------- loop ---------- */
var lock=null, asked=false; function wake(){ var m=nowSec()-L.day*86400, want=L.wake&&!document.hidden&&Core.isTday(L.day)&&m>T0-120&&m<T2+60&&navigator.wakeLock; if(want&&!lock&&!asked){ asked=true; navigator.wakeLock.request('screen').then(function(l){ lock=l; asked=false; l.addEventListener('release',function(){ lock=null; }); }).catch(function(){ setTimeout(function(){ asked=false; },20000); }); } else if(!want&&lock){ lock.release(); lock=null; } }
function life(){
  var s=nowSec(), d=Math.floor(s/86400), m=s-d*86400, spot=Core.isTday(d)&&m>=525*60&&m<T2+360, st=Feed.st, idle=(Date.now()-st.lastMsg)/SPD; today(); files(); wake();
  if(spot){
    if(st.state==='idle') Feed.open(); else if(st.state==='open'&&idle>30000) Feed.kick();
    if(st.state==='open'&&!Fast.running()) Fast.start(function(){ var r=later(); return r?['TXF-S',r.sym]:['TXF-S']; },window.TXO_GAP||1000); else if(st.state!=='open'&&Fast.running()) Fast.stop();
  }else{ if(Fast.running()) Fast.stop(); if(st.state==='idle'&&!L.once){ L.once=true; Feed.open(); } else if(st.state==='open'&&(Date.now()-st.since)/SPD>25000) Feed.close(); }
}
setInterval(function(){ try{ life(); options(); }catch(e){ if(!life.e){ life.e=1; console.error(e); } } },1000/Math.min(SPD,4));
setInterval(function(){ if(document.hidden) return; try{ paint(); }catch(e){ if(!paint.e){ paint.e=1; console.error(e); } } },SPD>1?100:500);
setInterval(function(){ if(L.save){ L.save=false; store(L.D); } },3000/Math.min(SPD,6)); window.addEventListener('pagehide',function(){ if(L.D&&L.save) store(L.D); });
document.addEventListener('visibilitychange',function(){ if(document.hidden){ if(L.D&&L.save) store(L.D); return; } if((Date.now()-Feed.st.lastMsg)/SPD>8000&&Feed.st.state!=='connecting') Feed.kick(); wake(); });
$('wakeRow').hidden=!navigator.wakeLock; $('wake').checked=L.wake; $('wake').addEventListener('change',function(){ L.wake=this.checked; try{ localStorage.setItem('txo.settle.wake',L.wake?'1':'0'); }catch(e){} wake(); });
(function(){ var b=$('proof'); PROOF.forEach(function(r){ var tr=el('tr'); r.forEach(function(c){ tr.appendChild(el('td',null,c)); }); b.appendChild(tr); }); })();
today(); subscribe(); life(); paint(); if(window.TXO_DEBUG) window.TXO_DEBUG={L:L,steps:steps,collect:collect,today:today,recover:recover,calc:calc,Feed:Feed,Fast:Fast,paint:paint};
