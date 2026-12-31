/* ==== APP  every push updates the quotes at once; the model and the table follow up to ten times a second, less on a slow phone ==== */
var $=function(id){return document.getElementById(id);};
function el(tag,cls,text){ var e=document.createElement(tag); if(cls) e.className=cls; if(text!=null) e.textContent=text; return e; }
var SVGNS='http://www.w3.org/2000/svg';
function sv(tag,attrs,text){ var e=document.createElementNS(SVGNS,tag); for(var k in attrs) e.setAttribute(k,attrs[k]); if(text!=null) e.textContent=text; return e; }
function put(node,txt){ if(node._t!==txt){ node._t=txt; node.textContent=txt; return true; } return false; }
function cls(node,c){ if(node._c!==c){ node._c=c; node.className=c; } }
function fmtInt(n){ return Math.round(n).toLocaleString('en-US'); }
function fmtP(p,exact){
  if(exact) return p===0?'0':(Math.abs(p-Math.round(p))<1e-9?fmtInt(p):p.toFixed(1));
  var r=Core.roundTick(p); if(r===0) return '<0.1';
  return r<50? r.toFixed(1) : fmtInt(r);
}
function fmtQ(v){ return v==null?'—': v<50? (Math.round(v*10)/10).toFixed(1) : fmtInt(v); }
function plain(v){ return v<0.05?'0':v<10?v.toFixed(1):String(Math.round(v)); }
function fmtB(v){ return v<0.05?'0': v<10? v.toFixed(1) : fmtInt(v); }
function sgn(v,d){ var a=Math.abs(v); return (v<0?'−':'+')+(a<50? a.toFixed(d==null?1:d) : fmtInt(a)); }
function pad2(n){ return (n<10?'0':'')+n; }
function clock(t){ var m=((t%1440)+1440)%1440; return pad2(Math.floor(m/60))+':'+pad2(m%60); }
function md(t){ var d=new Date(t*60000); return (d.getUTCMonth()+1)+'/'+d.getUTCDate(); }
function stamp(t){ return md(t)+' '+clock(t); }
function hms(s){ return s&&s.length>=6? s.slice(0,2)+':'+s.slice(2,4)+':'+s.slice(4,6) : '—'; }
function nowMin(){ return Math.floor(Date.now()/60000)+480; }                    // Taipei wall clock, whatever the device's zone
function dayWord(t,ref){ var d0=Math.floor(ref/1440), d=Math.floor(t/1440); return d===d0?'今天':d===d0+1?'明天':md(t); }

/* ---------- state ---------- */
var S={cid:null,target:null,when:{k:'now'},ivMode:'model',ivAdj:0,basisUser:null,dense:false,fast:true,lo:0,hi:0,mid:false,open:null,paused:false,wake:false};
var L={front:null,tx:null,spotR:null,list:[],c:null,sub:null,C:null,night:null,center:0,plan:null,dirty:false,ks:[],nks:[],next:null,nextC:null,subAt:0,custom:null,lastTick:0,optAt:0,built:0,builtMin:0,Fn:0,F1:0,last:null,txAt:0};
var KEY='txo.live.1';
try{ var sv0=JSON.parse(localStorage.getItem(KEY)||'{}'); ['cid','target','ivMode','ivAdj','dense','wake','fast'].forEach(function(k){ if(sv0[k]!=null) S[k]=sv0[k]; }); }catch(e){}
function save(){ try{ localStorage.setItem(KEY,JSON.stringify({cid:S.cid,target:S.target,ivMode:S.ivMode,ivAdj:S.ivAdj,dense:S.dense,wake:S.wake,fast:S.fast,warm:warm})); }catch(e){} }
// What was on screen last time, so that the first message to the exchange can already ask for the right chain.
var warm=(sv0&&sv0.warm)||null;
function lite(c){ return c?{id:c.id,pre:c.pre,p:c.p,name:c.name,ts:c.ts,label:c.label}:null; }
function keepWarm(){ if(!L.c||L.c.id==='custom'||!L.tx) return; var k=[L.center,L.night,L.c.id,L.c.ts,L.next?L.next.id:''].join(); if(keepWarm.k!==k){ keepWarm.k=k; warm={tx:L.center,night:L.night,c:lite(L.c),next:lite(L.next)}; save(); } }
function opts(C){ return {mode:S.ivMode, ivMult:(1+S.ivAdj/100)*C.lvl}; }

/* ---------- subscriptions: futures -> contracts -> one full chain ----------
   A subscription replaces the previous one and is answered with a full snapshot, so the list is only sent again when the plan changes:
   another session, another contract, or the index more than 3% away from the centre of the chain. */
function grid(tx){ return Math.round(tx/500)*500; }
function find(id){ for(var i=0;i<L.list.length;i++) if(L.list[i].id===id) return i; return -1; }
function aim(c,next,center){
  L.center=center; if(!L.c||L.c.id!=='custom') L.c=c; L.sub=c; L.ks=c?Market.strikes(c,center):[];
  if((L.next?L.next.id:'')!==(next?next.id:'')) L.nextC=null; L.next=next||null; L.nks=next?Market.strikes(next,center,0.03):[];
}
function resubscribe(now,probe){
  var list=Market.futures(now);
  if(L.center){
    if(probe){ list=list.concat(Market.probes(now,L.center,L.night)); L.probedAt=now; L.probedNight=L.night; }
    if(L.sub) list=list.concat(Market.chain(L.sub,L.ks,L.night)); if(L.next) list=list.concat(Market.chain(L.next,L.nks,L.night));
  }
  var seen={}; Feed.subscribe(list.filter(function(s){ return seen[s]?false:(seen[s]=1); })); L.subAt=Date.now();
}
function steer(now){
  var ms=Date.now(), quiet=ms-Math.max(L.subAt,Feed.st.lastSnap)>250, k=L.sub?find(L.sub.id):-1, c=L.sub, nx=L.next;   // the answer to a subscription comes in one burst
  if(k<0&&L.list.length&&quiet) k=Math.max(find(S.cid),0);
  if(k>=0){ c=L.list[k]; if(L.list[k+1]||quiet) nx=L.list[k+1]||null; }
  var g=L.center&&Math.abs(L.tx/L.center-1)<0.03?L.center:grid(L.tx), key=[L.night,g,c?c.id:'',nx?nx.id:''].join('|');
  var probe=L.probedNight!==L.night||now-L.probedAt>360||(!L.list.length&&ms-L.subAt>5000);
  if(key===L.plan&&!probe) return;
  if(c&&L.sub&&c.id!==L.sub.id&&L.c&&L.c.id!=='custom') fresh();
  L.plan=key; aim(c,nx,g); if(c&&S.cid!=='custom') S.cid=c.id; resubscribe(now,probe);
}
function fresh(){ L.C=null; S.open=null; S.lo=S.hi=0; S.mid=false; S.basisUser=null; $('basis').value=''; HIST=[]; CHK=null; TR=[]; }
function chooseContract(id){
  if(id===S.cid&&L.c&&L.c.id===id) return;
  fresh(); S.cid=id; if(id==='custom'){ L.c=L.custom.c; L.C=L.custom.C; return; }
  var k=find(id); if(k<0) return; if(L.sub&&L.sub.id===id){ L.c=L.sub; return; }
  L.c=null; L.sub=L.list[k]; L.next=L.list[k+1]||null; steer(nowMin()); L.c=L.sub;
}
Feed.on.reset=function(){ L.dirty=true; };
Feed.on.state=function(){ L.dirty=true; paintLive(); };

/* ---------- market -> model ---------- */
function market(){
  var now=nowMin(), f=Market.front(now), tx=f&&Market.mid(f.r); if(tx==null) return false; L.last=Market.price(f.r);
  if(f.night!==L.night&&L.center) L.plan=null;
  if(!L.txAt||L.night!==f.night) L.txAt=Date.now(); L.front=f; L.tx=tx; L.night=f.night; L.spotR=Feed.get(Market.spot(f.night));
  var list=Market.contracts(now), key=list.map(function(c){return c.id+c.ts;}).join();
  if(key!==L.key&&list.length&&(!L.sub||L.sub.ts<=now||list.some(function(c){return c.id===L.sub.id;}))){ L.key=key; L.list=list; L.chipsDirty=true; }
  steer(now);
  // Option quotes come in batches that belong to one moment, together with the futures price of that moment. The smile is rebuilt once per
  // batch; in between only the futures price moves, and the smile is carried along with it.
  var ms=Date.now(), batch=L.optAt>L.built&&(ms-L.optAt>=50||ms-L.built>900);
  if(L.sub&&L.c&&L.c.id!=='custom'&&(batch||L.builtMin!==now||!L.C||!L.C.M||L.C.id!==L.c.id)){
    L.C=model(L.c,L.ks,L.C,now); if(L.next) L.nextC=model(L.next,L.nks,L.nextC,now,true); L.built=ms; L.builtMin=now; keepWarm();
  }
  return true;
}
// Build the smile from the live quotes. When there are too few of them (thin series, first seconds after an open, after the close) the best
// earlier smile is carried forward instead: the last good live one or yesterday's settlement prices, whichever is newer, with its level
// corrected by the quotes that are usable.
function model(c,ks,old,now,light){
  var rows=Market.rows(c,ks,L.night,L.front.stamp), tq=Math.min(now,L.front.end||now), both=0, near=0, best=null;
  rows.forEach(function(r){ if(r.c!=null&&r.p!=null){ both++; if(Math.abs(r.k/L.tx-1)<=0.02) near++; } });
  if(tq<c.ts&&both>=(light?5:8)&&near>=(light?3:4)){
    try{
      var use=rows.filter(function(r){return r.c!=null||r.p!=null;}), F=Core.parity(use), ms=Date.now(), gapNow=F-P.bf*L.tx, e=light?null:model.ema;
      if(!light){ if(e&&e.id===c.id+L.night&&ms-e.ms<15000) gapNow=e.v+(1-Math.exp(-(ms-e.ms)/5000))*(gapNow-e.v); model.ema={id:c.id+L.night,ms:ms,v:gapNow}; F=gapNow+P.bf*L.tx; }   // the gap to the future, averaged over about five seconds
      var M=Core.buildModel(use,tq,c.ts,F); if(M.s0>0&&Math.abs(M.F0/L.tx-1)<0.06){ if(!light) since(c,ks,M); return {id:c.id,M:M,tx:L.tx,tq:tq,rows:rows,src:'live',lvl:1}; } }catch(e){}
  }
  if(light) return null;
  if(old&&old.id===c.id&&old.M) best=old;
  if(Date.now()-Feed.st.lastSnap>400&&L.front.r.ref){
    var z=Market.settled(c,ks,L.night,L.tx);
    if(z&&z.tq<c.ts&&(!best||z.tq>best.M.tq||(best.src==='ref'&&z.tq!==best.M.tq))){ try{ var R=Core.buildModel(z.rows,z.tq,c.ts); if(R.s0>0) best={id:c.id,M:R,tx:L.front.r.ref,tq:z.tq,src:'ref'}; }catch(e){} }
  }
  if(!best) return {id:c.id,M:null,rows:rows};
  var lv=level(best,rows,now); return {id:c.id,M:best.M,tx:best.tx,tq:best.M.tq,rows:rows,src:best.src==='ref'?'ref':'held',lvl:lv.f,n:lv.n};
}
// What changed since the last settlement prices: the at-the-money level (M.ds, log) and the gap to the future (M.dg, points). The settlement
// smile is built once per series and session.
function since(c,ks,M){
  var k=c.id+L.night+Math.floor(M.tq/1440), z=since.c; if(!z||z.k!==k||(z.v==null&&Date.now()-z.at>10000)){
    var s=Market.settled(c,ks,L.night,L.tx), v=null, g=null; if(s&&s.tq<c.ts&&s.tq<M.tq-30&&L.front.r.ref){ try{ var R=Core.buildModel(s.rows,s.tq,c.ts); if(R.s0>0&&Math.abs(R.F0/L.front.r.ref-1)<0.05){ v=Core.levelOf(R); g=L.front.r.ref-R.F0; } }catch(e){} } z=since.c={k:k,v:v,g:g,at:Date.now()}; }
  if(z.v==null) return; M.ds=Math.min(Math.max(Core.levelOf(M)-z.v,-0.35),0.35); M.dg=Math.min(Math.max(L.tx-M.F0-z.g,-150),150);
}
function level(C,rows,now){
  var M=C.M, F=M.F0+P.bf*(L.tx-C.tx)+Core.gapBack(M,now-M.tq), sn=Core.scenario(M,F,now-M.tq,{mode:'model'}), a=[];
  rows.forEach(function(x){ var cp=x.k>=F?'c':'p', v=cp==='c'?x.c:x.p; if(v==null||v<1||Math.abs(Math.log(x.k/F))>2.5*sn.sAtm) return; var s1=Core.impliedS(v,F,x.k,cp); if(s1) a.push(Math.log(s1/Core.volAt(M,sn,x.k))); });
  return {n:a.length,f:a.length>=4?Math.exp(Math.min(Math.max(Core.median(a),-0.35),0.35)):1};
}

/* ---------- scenario ---------- */
var CPC={key:''};
function checkpoints(M,now){
  var key=M.ts+'|'+now; if(CPC.key===key) return CPC;
  var out=[{id:'now',label:'現在',t:now}], seen={}, d0=Math.floor(now/1440), dE=Math.floor(M.ts/1440), d; seen[now]=1;
  function add(t,label,rel){ if(t<now+(rel?5:10)||t>M.ts-10||seen[t]||!Core.tradable(t)) return; seen[t]=1; out.push({id:rel?'r'+rel:'t'+t,label:label,t:t,rel:rel}); }
  add(now+15,'15 分鐘後',15); add(now+30,'30 分鐘後',30); add(now+60,'1 小時後',60); add(now+180,'3 小時後',180);
  for(d=d0;d<=dE;d++){
    var b=d*1440, w=dayWord(b+720,now), fine=(d-d0<=1)||d===dE;
    if(Core.isTday(d-1)&&fine) add(b+300,w+' 05:00 夜盤收');
    if(Core.isTday(d)){
      add(b+525,w+' 08:45 開盤');
      if(fine){ add(b+570,w+' 09:30'); add(b+630,w+' 10:30'); add(b+690,w+' 11:30'); add(b+750,w+' 12:30'); add(b+780,w+' 13:00'); }
      if(d!==dE) add(b+825,w+' 13:45 收盤');
      if(fine&&d!==dE){ add(b+900,w+' 15:00 夜盤開'); add(b+1350,w+' 22:30'); }
    }
  }
  out.sort(function(a,b){return a.t-b.t;}); out.push({id:'settle',label:'結算',t:M.ts});
  var slots=[now], t; for(t=Math.ceil((now+1)/5)*5;t<M.ts;t+=5) if(Core.tradable(t)) slots.push(t); slots.push(M.ts);
  CPC={key:key,cps:out,slots:slots}; return CPC;
}
function scene(){
  var C=L.C; if(!C||!C.M) return null;
  var M=C.M, now=Math.min(Math.max(nowMin(),M.tq),M.ts), cc=checkpoints(M,now), cps=cc.cps, cp=cps[0], txN=C.custom?C.tx:L.tx, W=S.when;
  if(W.k==='settle'||(W.k==='abs'&&W.t>=M.ts-4)) cp=cps[cps.length-1];
  else if(W.k==='abs'&&W.t>now){ cp={id:'custom',t:W.t}; cps.forEach(function(x){ if(x.t===W.t) cp=x; }); }
  else if(W.k==='rel'){ var t=now+W.m; if(!Core.tradable(t)){ var o=Market.nextOpen(t); t=o==null?t:o; } if(t>=M.ts-4) cp=cps[cps.length-1]; else { cp={id:'r'+W.m,t:t,rel:W.m}; cps.forEach(function(x){ if(x.rel===W.m||x.t===t) cp=x; }); } }
  var settle=cp.id==='settle', nowI=now-M.tq;
  // The contract's own forward moves a little less than the future (measured); a typed gap overrides it.
  function fwd(level,at){ return S.basisUser!=null? level-S.basisUser : M.F0+P.bf*(level-C.tx)+Core.gapBack(M,at); }
  var i=cp.t-M.tq, F1=settle?S.target:fwd(S.target,i);
  var sc={C:C,M:M,now:now,nowI:nowI,cps:cps,slots:cc.slots,cp:cp,i:i,settle:settle,fwd:fwd,F1:F1,tx:txN,px:C.custom?C.tx:L.last,Fn:fwd(txN,nowI),
    text:cp.id==='now'?'現在':settle?'結算 '+stamp(M.ts):cp.rel?cp.rel>=60?(cp.rel/60)+' 小時後（'+clock(cp.t)+'）':cp.rel+' 分鐘後（'+clock(cp.t)+'）':dayWord(cp.t,now)+' '+clock(cp.t)};
  L.Fn=sc.Fn; L.F1=F1; sc.sn=Core.scenario(M,F1,settle?M.N:i,opts(C)); sc.snNow=Core.scenario(M,sc.Fn,nowI,{mode:'model',ivMult:C.lvl});
  return sc;
}
function snFor(sc,level,i){ return Core.scenario(sc.M,sc.fwd(level,i),i,opts(sc.C)); }
function priceFor(sc,K,sd,level,cp){ cp=cp||sc.cp; if(cp.id==='settle') return Core.intrinsic(level,K,sd); var i=cp.t-sc.M.tq; return Core.priceAt(sc.M,snFor(sc,level,i),K,sd); }
// Market-implied (risk-neutral) probability that the settlement ends beyond a level, read off the current smile.
function probBeyond(sc,F,above){
  var d=25, a=Core.priceAt(sc.M,sc.snNow,F-d,'c'), b=Core.priceAt(sc.M,sc.snNow,F+d,'c'), p=Math.min(Math.max((a-b)/(2*d),0),1); return above?p:1-p;
}
// Annualised volatility on the variance clock, so that lunch hours and nights do not make it look as if it moved.
var YR={d:-1,u:0};
function yearUnits(t){ var d=Math.floor(t/1440); if(YR.d!==d){ var u=0; for(var i=0;i<28*1440;i++) u+=Core.weightAt(d*1440+i)/60; YR={d:d,u:u/28*365}; } return YR.u; }
function annIV(s,M,i){ var u=M.rem(i); return u>1e-6? s*Math.sqrt(yearUnits(M.tq)/u)*100 : NaN; }
function frontLoad(){
  var a=L.C&&L.C.M, b=L.nextC&&L.nextC.M; if(!a||!b||L.C.custom) return null;
  var va=a.s0*a.s0, vb=b.s0*b.s0; if(!(b.U0>a.U0*1.15)||!(vb>va)) return null; return (va/a.U0)/((vb-va)/(b.U0-a.U0));
}

/* ---------- header ---------- */
var RM=typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)').matches;
function flash(node,up){ if(RM||!node.animate) return; node.animate([{backgroundColor:up?'color-mix(in srgb, var(--up) 32%, transparent)':'color-mix(in srgb, var(--down) 32%, transparent)'},{backgroundColor:'transparent'}],{duration:450,easing:'ease-out'}); }
function paintTape(){
  var f=L.front; if(!f) return; var r=f.r, last=L.last, n=$('txPx'), old=n._v;                  // the last trade, or the middle of the book once the book has left it behind
  put($('txName'),'台指期 '+(f.p.m+1)+' 月'+(f.night?'（夜盤）':'（日盤）'));
  if(last!=null){ if(put(n,fmtInt(last))&&old!=null&&old!==last) flash(n,last>old); n._v=last; }
  if(last!=null&&r.ref){ var d=last-r.ref; put($('txChg'),(d>0?'▲':d<0?'▼':'')+fmtInt(Math.abs(d))+' '+(d>0?'+':d<0?'−':'')+Math.abs(d/r.ref*100).toFixed(2)+'%'); cls($('txChg'),'chg '+(d>0?'up':d<0?'down':'')); cls(n,'big '+(d>0?'up':d<0?'down':'')); }
  put($('txO'),fmtQ(r.o)); put($('txH'),fmtQ(r.h)); put($('txL'),fmtQ(r.lo)); put($('txT'),hms(r.t));
  var vx=Feed.get('TAIWANVIX'), vv=vx&&(vx.l!=null?vx.l:vx.ref); put($('vix'),vv!=null?vv.toFixed(1)+(vx.l==null?'（前一日）':''):'—');
  var s=L.spotR; put($('spot'),s&&s.l!=null?fmtInt(s.l):s&&s.ref!=null?fmtInt(s.ref)+'（前一日）':'—');
}
function paintLive(){
  var b=$('liveBtn'), st=Feed.st, now=nowMin(), open=Market.isOpen(now), age=(Date.now()-Math.max(st.lastMsg,Fast.st.lastMsg))/1000, t, s;
  if(S.paused){ s='off'; t='已暫停，點這裡繼續'; }
  else if(st.state==='open'){
    if(!open){ s='off'; t='休市中'; }
    else if(age>12){ s="bad"; t=Math.round(age)+' 秒沒有新報價'; }
    else if(Fast.rate()>=0.8&&L.txAt&&Date.now()-L.txAt>(L.night?12000:4000)){ s='bad'; t='交易所停了 '+Math.round((Date.now()-L.txAt)/1000)+' 秒'; }   // we ask, it answers, but its copy of the future stands still
    else { s='on'; var r=Fast.rate(); t=Fast.running()&&r>=0.8?'即時 每秒 '+Math.round(r)+' 次':'每 5 秒更新'; }
  }else if(st.state==='connecting'){ s='off'; t='連線中'; }
  else if(st.state==='waiting'){ s='bad'; t='斷線，'+Math.max(0,Math.ceil((st.nextTry-Date.now())/1000))+' 秒後重連'; }
  else { s='off'; t=open?'未連線':'休市中'; }
  b.dataset.s=s; put($('liveTxt'),t); b.setAttribute('aria-pressed',String(S.paused));
  if(s==='on'&&!RM&&st.total+Fast.st.total!==paintLive.n){ paintLive.n=st.total+Fast.st.total; var d=$('liveDot'); d.classList.remove('beat'); void d.offsetWidth; d.classList.add('beat'); }
}
var STAT={}, PASS=[];
function paintStats(){
  if(!$('livePanel').open||(paintStats.at&&Date.now()-paintStats.at<900)) return; var ms=paintStats.at=Date.now(), st=Feed.st; while(PASS.length&&ms-PASS[0]>10000) PASS.shift();
  function row(k,v){ var r=STAT[k]; if(!r){ r=STAT[k]=[el('dt',null,k),el('dd')]; $('stats').appendChild(r[0]); $('stats').appendChild(r[1]); } put(r[1],v); }
  var f=Fast.running(), fs=Fast.st;
  row('台指期',f&&fs.rtt!=null?'每秒 '+Fast.rate().toFixed(1)+' 次，來回 '+Math.round(fs.rtt)+' 毫秒':fs.state==='rest'?'每 5 秒（加速暫停到 '+clock(Math.floor(fs.until/60000)+480)+'）':st.state==='open'?'每 5 秒':'沒有連線');
  row('選擇權',(f?'附近 '+nearby().length+' 檔每秒 1 次，':'')+(st.state==='open'?'整條 '+Feed.want().length+' 檔每 5 秒':'沒有連線'));
  row('畫面重算','每秒 '+(PASS.length/10).toFixed(1)+' 次，每次 '+COST.toFixed(0)+' 毫秒'); row('用掉流量','約 '+((st.bytes+fs.bytes)/ZIP/1048576).toFixed(1)+' MB');
}
function paintNotice(sc){
  var box=$('stale'), st=Feed.st, now=nowMin(), txt='', btn=false, never=!L.front;
  if(!never&&!Market.isOpen(now)&&!(L.C&&L.C.custom)){
    var o=Market.nextOpen(now); txt='休市中，用的是'+(L.front.night?'夜盤':'日盤')+'最後的報價'+(L.front.end?'（'+stamp(L.front.end)+'）':'')+'，「現在」已算進之後流失的時間價值。'+(o?dayWord(o,now)+' '+clock(o)+' 自動接上即時報價。':''); var pre=Market.preopen(L.front.p); if(pre) txt+='開盤前試撮 '+fmtInt(pre.price)+'（'+hms(pre.t)+'）。';
  }else if(st.state==='waiting'&&st.tries>=3){ txt='連不上期交所的行情推播（'+(st.lastErr||'沒有回應')+'）。學校或公司的網路可能擋住，換成行動網路再試；也可以在「進階設定」自己貼報價。'; btn=true; }
  if(sc&&!sc.C.custom&&sc.C.src!=='live'){ txt+=(txt?' ':'')+(sc.C.src==='ref'?'這個契約現在能用的買賣報價太少，改從 '+md(sc.M.tq)+' 日盤的結算價推算到現在，區間比較寬':'買賣報價暫時不夠算新的波動率，先沿用 '+stamp(sc.M.tq)+' 的波動率，只更新指數')+(sc.C.lvl!==1?'；波動率水準用現有的 '+sc.C.n+' 筆報價校正過。':'。'); }
  if(sc&&sc.C.custom) txt='現在用的是你自己貼的報價（'+stamp(sc.M.tq)+'），不會即時更新。點上面的契約可以回到即時報價。';
  if(put(box,txt)) { box.hidden=!txt; }
  if(btn&&txt&&!box.querySelector('button')){ var b=el('button','btn','現在重連'); b.type='button'; b.addEventListener('click',function(){ box._t=null; Feed.kick(); }); box.appendChild(el('br')); box.appendChild(b); }
}
function paintChips(){
  if(!L.chipsDirty&&paintChips.sel===S.cid) return; L.chipsDirty=false; paintChips.sel=S.cid;
  var box=$('contractChips'); box.textContent=''; var all=L.list.slice(0,8); if(L.custom) all=[L.custom.c].concat(all);
  all.forEach(function(c,n){ var b=el('button','chip',c.label); b.type='button'; b.id='cc'+n; b.setAttribute('aria-pressed',String(c.id===S.cid)); b.addEventListener('click',function(){ chooseContract(c.id); save(); L.dirty=true; tick(true); }); box.appendChild(b); });
}

/* ---------- controls ---------- */
function limits(tx){ return [Math.floor(tx*0.88/50)*50, Math.ceil(tx*1.12/50)*50]; }
function paintControls(sc){
  var tx=sc.tx, lm=limits(tx), rg=$('targetRange'), tg=$('target');
  if(+rg.min!==lm[0]||+rg.max!==lm[1]){ rg.min=tg.min=lm[0]; rg.max=tg.max=lm[1]; }
  if(!(S.target>=lm[0]&&S.target<=lm[1])) S.target=Math.round(tx/100)*100-500;
  var t2=$('target2'); if(t2.min!==rg.min){ t2.min=rg.min; t2.max=rg.max; } if(document.activeElement!==t2&&+t2.value!==S.target) t2.value=S.target; put($('mbTx'),'現價 '+fmtInt(sc.px)); put($('mbWhen'),sc.text.replace(/（.*/,''));
  if(document.activeElement!==tg&&+tg.value!==S.target) tg.value=S.target; if(+rg.value!==S.target) rg.value=S.target;
  put($('tNow'),'回到現價 '+fmtInt(sc.px)); put($('targetLabel'),sc.settle?'最後結算價（加權指數）是這個價位':'台指期近月到這個價位'); put($('whenText'),sc.text);
  var wc=$('whenChips'), key=sc.cps.map(function(x){return x.id+x.label;}).join()+'|'+sc.cp.id;
  if(wc._k!==key){ wc._k=key; var sl=wc.scrollLeft; wc.textContent='';
    sc.cps.forEach(function(x,n){ var b=el('button','chip',x.label); b.type='button'; b.id='wc'+n; b.setAttribute('aria-pressed',String(x.id===sc.cp.id));
      b.addEventListener('click',function(){ S.when=x.id==='now'?{k:'now'}:x.id==='settle'?{k:'settle'}:x.rel?{k:'rel',m:x.rel}:{k:'abs',t:x.t}; paint(); }); wc.appendChild(b); }); wc.scrollLeft=sl; }
  var wr=$('whenRange'), bi=0; if(document.activeElement!==wr||wr._k!==sc.slots.length){ wr._k=sc.slots.length; sc.slots.forEach(function(x,n){ if(Math.abs(x-sc.cp.t)<Math.abs(sc.slots[bi]-sc.cp.t)) bi=n; }); wr.max=sc.slots.length-1; wr.value=bi; }
  Array.prototype.forEach.call($('ivChips').children,function(b){ b.setAttribute('aria-pressed',String(b.dataset.m===S.ivMode)); });
  var gap=sc.C.tx-sc.M.F0; $('basis').placeholder=String(Math.round(gap));
  put($('basisHint'),'現在量到的差距是 '+Math.round(gap)+' 點。留白時，模型假設台指期每動 100 點、隱含指數動 '+Math.round(P.bf*100)+' 點，而且差距比上次結算時變大或變小的部分，之後會慢慢回去；填了數字就改用固定差距。');
}
var HYS={};
function above(k,v,lim){ HYS[k]=v>lim||(HYS[k]&&v>lim*0.94); return HYS[k]; }                 // keeps a notice from flickering at its threshold
function paintSummary(sc){
  var M=sc.M, exact=sc.settle, ref=exact?sc.Fn:sc.px, diff=S.target-ref, sRem=sc.snNow.sAtm, move=Math.abs(Math.log(sc.F1/sc.Fn))/sRem;
  put($('kvD1'),exact?'離隱含指數':'離現價'); put($('kvDiff'),Math.abs(diff)<0.5?'0':(diff<0?'−':'+')+fmtInt(Math.abs(diff))+' '+(diff<0?'−':'+')+Math.abs(diff/ref*100).toFixed(1)+'%');
  put($('kvSd'),move.toFixed(1)); put($('kvOne'),'±'+fmtInt(sc.Fn*sRem));
  if(exact){ put($('kvDecay'),'0%'); put($('kvIv'),'—'); }
  else{ put($('kvDecay'),Math.round(Math.sqrt(sc.sn.frac/Math.max(M.frac(sc.nowI),1e-9))*100)+'%'); put($('kvIv'),'×'+(Math.exp(sc.sn.resp+sc.sn.hab)*(1+S.ivAdj/100)).toFixed(2)); }
  var up=diff>=0, pb=probBeyond(sc,exact?S.target:sc.F1,up)*100; put($('kvPl'),'隱含：結算更'+(up?'高':'低')); put($('kvP'),pb<1?'不到 1%':pb>99?'超過 99%':Math.round(pb)+'%');
  var gap=sc.tx-sc.Fn, iv=annIV(sRem,M,sc.nowI);
  put($('status'),L.c?'隱含指數 '+fmtInt(sc.Fn)+'（比台指期'+(gap>=0?'低 ':'高 ')+fmtInt(Math.abs(gap))+'），價平 IV '+(isFinite(iv)?iv.toFixed(1)+'%':'—'):'');
  var bt=exact?'結算時的價值由最後結算價直接決定，沒有模型誤差。這裡輸入的價位會被當成結算價，也就是加權指數 13:00 到 13:25 每 5 秒一筆、再加收盤指數的平均，不是台指期。':''; if(put($('band'),bt)) $('band').hidden=!bt;
  var warn=[], tte=(M.ts-sc.cp.t)/60, u=Math.abs(sc.sn.uRaw), a3=above('u3',u,3), a2=above('u2',u,2);
  if(!exact){
    if(a3) warn.push('這個變動超過 3 個標準差，已經在回測樣本之外，數字只能當粗估。'); else if(a2) warn.push('超過 2 個標準差的變動在回測裡很少，區間比較寬。');
    if(tte<=0.5) warn.push('這個時間已經在算結算平均了，結算價有一部分已經固定，模型誤差也比較大。即時平均看上面的「結算平均」。');
    else if(tte<=5&&M.ts-sc.now<=1440) warn.push('結算日當天，台指期和這個契約隱含指數的價差會變動，區間已經放寬。');
    if(S.basisUser!=null) warn.push('你填了固定差距 '+S.basisUser+' 點，沒有用回測量到的連動比例。');
  }
  var wt=warn.join(' '); if(put($('warn'),wt)) $('warn').hidden=!wt;
  var fl=frontLoad(), show=fl!=null&&(above('fl',fl,1.3)||above('fl2',1/fl,1.3)), nt='';
  if(show) nt='期限結構：'+L.c.label+' 到期前，每單位時間的隱含變異數比之後到 '+L.next.label+' 結算的那一段'+(fl>1?'高 ':'低 ')+(Math.round(Math.abs(fl-1)*20)*5)+'%。'+(fl>1?'市場可能把近期的事件算在裡面，事件過後 IV 會掉得比試算快。':'之後的 IV 可能比試算高。')+'這個訊號樣本不足、尚未驗證，沒有放進試算。';
  if(put($('tsNote'),nt)) $('tsNote').hidden=!nt;
}

/* ---------- T-quote: rows are built once and then only their text changes, so taps never miss ---------- */
var T={key:'',rows:[],det:null};
function mid(r,sd){ return sd==='c'?(r.nc===false?null:r.c):(r.np===false?null:r.p); }          // null when the market is one-sided or too wide to mean anything
function shown(sc){
  // The visible window follows the two index levels in whole strikes, and only once they have really moved, so rows do not come and go.
  var F1=sc.F1, Fn=sc.Fn, w0=shown.w; function snap(v,old){ return old!=null&&Math.abs(v-old)<=90?old:Math.round(v/100)*100; }
  var l=snap(Math.min(F1,Fn),w0&&w0.id===sc.C.id?w0.l:null), h=snap(Math.max(F1,Fn),w0&&w0.id===sc.C.id?w0.h:null); shown.w={id:sc.C.id,l:l,h:h};
  var lo1=l-800-S.lo, hi2=h+800+S.hi, a=l+800, b=h-800;
  var all=sc.C.rows.filter(function(r){ return S.dense||r.k%100===0; }), hid=0, vis=[];
  all.forEach(function(r){ if(r.k<lo1||r.k>hi2) return; if(S.mid||b<=a||r.k<=a||r.k>=b) vis.push(r); else hid++; });
  function near(v){ var best=null,d=1e9; all.forEach(function(r){ var x=Math.abs(r.k-v); if(x<d){d=x;best=r.k;} }); return best; }
  return {all:all,vis:vis,hid:hid,b:b,a:a,below:all.length&&all[0].k<lo1,over:all.length&&all[all.length-1].k>hi2,kT:near(F1),kN:near(Fn)};
}
function buildTable(sc,w){
  var tb=$('tqBody'); tb.textContent=''; T.rows=[]; T.det=null;
  function more(label,fn){ var tr=el('tr','gap'), td=el('td'); td.colSpan=3; var b=el('button','rowbtn',label); b.type='button'; b.addEventListener('click',fn); td.appendChild(b); tr.appendChild(td); tb.appendChild(tr); }
  if(w.below) more('看更低的履約價',function(){ S.lo+=1000; paint(); });
  var gap=false;
  w.vis.forEach(function(r){
    if(!S.mid&&!gap&&w.hid>0&&r.k>=w.b&&w.b>w.a){ gap=true; more('中間還有 '+w.hid+' 個履約價，點這裡展開',function(){ S.mid=true; paint(); }); }
    var tr=el('tr'), row={k:r.k,s:{}};
    function side(sd){
      var td=el('td'), b=el('button','cell '+(sd==='c'?'call':'put')), px=el('span','px'), sub=el('span','sub'), lb=el('span'), cur=el('span','cur'), g=el('span'), rng=el('span','rng');
      b.type='button'; b.id='cell-'+r.k+'-'+sd; b.setAttribute('aria-expanded',String(!!(S.open&&S.open.k===r.k&&S.open.cp===sd)));
      sub.appendChild(lb); sub.appendChild(cur); sub.appendChild(document.createTextNode(' ')); sub.appendChild(g); b.appendChild(px); b.appendChild(rng); b.appendChild(sub); td.appendChild(b);
      b.addEventListener('click',function(){ S.open=S.open&&S.open.k===r.k&&S.open.cp===sd?null:{k:r.k,cp:sd}; paint(); });
      row.s[sd]={td:td,b:b,px:px,lb:lb,cur:cur,g:g,rng:rng}; return td;
    }
    tr.appendChild(side('c')); row.tk=el('td','k',String(r.k)); tr.appendChild(row.tk); tr.appendChild(side('p')); tb.appendChild(tr); T.rows.push(row);
    if(S.open&&S.open.k===r.k){ T.det=makeDetail(S.open.k,S.open.cp); tb.appendChild(T.det.tr); }
  });
  if(w.over) more('看更高的履約價',function(){ S.hi+=1000; paint(); });
}
function paintTable(sc){
  var w=shown(sc), key=[sc.C.id,sc.settle,S.dense,S.mid,S.lo,S.hi,w.below,w.over,w.hid,S.open?S.open.k+S.open.cp:'',w.vis.map(function(r){return r.k;}).join()].join('|');
  if(T.key!==key){ T.key=key; buildTable(sc,w); $('tq').hidden=false; $('empty').hidden=true; }
  var by={}; w.vis.forEach(function(r){ by[r.k]=r; });
  T.rows.forEach(function(x){
    var r=by[x.k]; if(!r) return; cls(x.tk,'k'+(x.k===w.kT?' atm':'')+(x.k===w.kN?' now':''));
    ['c','p'].forEach(function(sd){
      var n=x.s[sd], v=sc.settle?Core.intrinsic(S.target,x.k,sd):Core.priceAt(sc.M,sc.sn,x.k,sd), q=mid(r,sd), bd=sc.settle?null:Core.band(sc.M,sc.sn,x.k,sd,v), old=n.cur._v;
      cls(n.td,(sd==='c'?x.k<sc.F1:x.k>sc.F1)?'itm':''); put(n.px,fmtP(v,sc.settle));
      var est=q==null, ref=est?Core.roundTick(Core.priceAt(sc.M,sc.snNow,x.k,sd)):q, d=(sc.settle?v:Core.roundTick(v))-ref; put(n.lb,est?'估 ':'現 ');
      if(put(n.cur,fmtQ(ref))&&old!=null&&!est&&old!==q) flash(n.cur,q>old); n.cur._v=q;
      if(Math.abs(d)<0.05){ put(n.g,'持平'); cls(n.g,''); } else { put(n.g,(d>0?'▲':'▼')+(Math.abs(d)<50?Math.abs(d).toFixed(1):fmtInt(Math.abs(d)))); cls(n.g,d>0?'up':'down'); }
      put(n.rng,bd?plain(bd.lo)+'–'+plain(bd.hi):'');
      if(n.b._l!==n.px._t){ n.b._l=n.px._t; n.b.setAttribute('aria-label',x.k+(sd==='c'?' Call':' Put')+' 試算價 '+n.px._t+(bd?'，八成區間 '+n.rng._t.replace('–',' 到 '):'')+'，點開看細節'); }
    });
  });
  if(T.det) T.det.update(sc,by[T.det.k]);
}

/* ---------- one option in detail ---------- */
function makeDetail(K,sd){
  var tr=el('tr','detail'), td=el('td'); td.colSpan=3; tr.appendChild(td);
  var h3=el('h3'), dl=el('dl','facts'), F={}; td.appendChild(h3); td.appendChild(dl);
  function fact(k,v){ var f=F[k]; if(!f){ f=F[k]={t:el('dt',null,k),d:el('dd')}; dl.appendChild(f.t); dl.appendChild(f.d); } var hide=v==null; f.t.hidden=f.d.hidden=hide; if(!hide) put(f.d,v); }
  var viz=el('div','viz'), h4=el('h4'), vsub=el('p','vsub'), lg=el('ul','legend'), l1=el('li'), l2=el('li'), l3=el('li'), l1t=el('span'), holder=el('div','curve'), tip=el('div','tip');
  l1.appendChild(el('span','key')); l1.appendChild(l1t); l3.appendChild(el('span','key kb')); l3.appendChild(document.createTextNode('八成區間')); l2.appendChild(el('span','key k2')); l2.appendChild(document.createTextNode('內含價值'));
  lg.appendChild(l1); lg.appendChild(l3); lg.appendChild(l2); tip.hidden=true; holder.tabIndex=0; holder.setAttribute('role','img');
  [h4,vsub,lg,holder,tip].forEach(function(n){ viz.appendChild(n); }); td.appendChild(viz);
  var wrap=el('div','scroll'), t=el('table','mini'), thead=el('thead'), tb=el('tbody'), hr=el('tr'), cells=[], tk=''; thead.appendChild(hr); t.appendChild(thead); t.appendChild(tb); wrap.appendChild(t); td.appendChild(wrap);
  td.appendChild(el('p','hint','「結算」那一欄把左邊的價位當成最後結算價（加權指數），其他欄當成台指期。敏感度已經包含指數變動時 IV 的反應。'));
  var G=null, curJ=-1, name=K+(sd==='c'?' Call':' Put');
  function px2j(e){ var rc=holder.getBoundingClientRect(); return Math.round(((e.clientX-rc.left)-G.l)/(G.w-G.l-G.r)*G.n); }
  function show(j){
    if(!G) return; j=Math.min(Math.max(j,0),G.n); curJ=j; var p=G.pts[j], cx=G.X(p.lv);
    G.cross.setAttribute('x1',cx); G.cross.setAttribute('x2',cx); G.cross.setAttribute('visibility','visible');
    G.dA.setAttribute('cx',cx); G.dA.setAttribute('cy',G.Y(p.a)); G.dA.setAttribute('visibility','visible'); G.dS.setAttribute('cx',cx); G.dS.setAttribute('cy',G.Y(p.s)); G.dS.setAttribute('visibility','visible');
    tip.textContent=''; tip.appendChild(el('div','thead','台指期 '+fmtInt(p.lv)));
    function row(c,val,label){ var r=el('div','trow'); r.appendChild(el('span','key'+(c?' '+c:''))); r.appendChild(el('b',null,val)); r.appendChild(document.createTextNode(label)); tip.appendChild(r); }
    row('',fmtP(p.a),G.lab); if(p.hi>p.lo+0.05) row('kb',fmtB(p.lo)+'–'+fmtB(p.hi),'八成區間'); row('k2',fmtB(p.s),'內含價值');
    tip.hidden=false; var bx=holder.offsetLeft+cx, tw=tip.offsetWidth||160; tip.style.left=Math.round(bx+12+tw>viz.clientWidth?bx-12-tw:bx+12)+'px'; tip.style.top=(holder.offsetTop+10)+'px';
  }
  function hide(){ tip.hidden=true; curJ=-1; if(G) [G.cross,G.dA,G.dS].forEach(function(e){ e.setAttribute('visibility','hidden'); }); }
  holder.addEventListener('pointermove',function(e){ if(G) show(px2j(e)); }); holder.addEventListener('pointerdown',function(e){ if(G) show(px2j(e)); });
  holder.addEventListener('pointerleave',hide); holder.addEventListener('blur',hide);
  holder.addEventListener('keydown',function(e){ if(e.key==='ArrowLeft'||e.key==='ArrowRight'){ e.preventDefault(); show((curJ<0?Math.round(G.n/2):curJ)+(e.key==='ArrowLeft'?-1:1)); } else if(e.key==='Escape') hide(); });
  function curve(sc){
    var M=sc.M, tx=sc.tx, exact=sc.settle, cpA=exact?sc.cps[0]:sc.cp, iA=cpA.t-M.tq, W=Math.max(Math.round(holder.clientWidth||300),240), H=190, m={l:44,r:14,t:10,b:26};
    var x0=Math.floor((Math.min(tx,S.target)-1200)/100)*100, x1=Math.ceil((Math.max(tx,S.target)+1200)/100)*100, n=56, pts=[], i, ymax=0;
    for(i=0;i<=n;i++){ var lv=x0+(x1-x0)*i/n, sn=snFor(sc,lv,iA), pa=Core.priceAt(M,sn,K,sd), bd=Core.band(M,sn,K,sd,pa), ps=Core.intrinsic(sn.F1,K,sd); pts.push({lv:lv,a:pa,lo:bd.lo,hi:bd.hi,s:ps}); ymax=Math.max(ymax,bd.hi,ps); }
    var step=[1,2,5,10,20,50,100,200,500,1000,2000,5000].filter(function(s){return ymax/s<=4.5;})[0]||5000; ymax=Math.max(Math.ceil(ymax/step)*step,step);
    function X(v){ return m.l+(v-x0)/(x1-x0)*(W-m.l-m.r); } function Y(v){ return m.t+(1-v/ymax)*(H-m.t-m.b); }
    var svg=sv('svg',{viewBox:'0 0 '+W+' '+H,width:W,height:H,'aria-hidden':'true'}), g, xv;
    for(g=0;g<=ymax+1e-9;g+=step){ svg.appendChild(sv('line',{x1:m.l,x2:W-m.r,y1:Y(g),y2:Y(g),stroke:'var(--grid)','stroke-width':1})); svg.appendChild(sv('text',{x:m.l-6,y:Y(g)+4,'text-anchor':'end'},fmtInt(g))); }
    var xs=(x1-x0)<=2000?500:(x1-x0)<=6000?1000:2000;
    for(xv=Math.ceil(x0/xs)*xs;xv<=x1;xv+=xs){ svg.appendChild(sv('text',{x:X(xv),y:H-8,'text-anchor':'middle'},fmtInt(xv))); svg.appendChild(sv('line',{x1:X(xv),x2:X(xv),y1:H-m.b,y2:H-m.b+4,stroke:'var(--grid)','stroke-width':1})); }
    function path(key){ return pts.map(function(p,j){return (j?'L':'M')+X(p.lv).toFixed(1)+' '+Y(p[key]).toFixed(1);}).join(' '); }
    svg.appendChild(sv('path',{d:path('hi')+' '+pts.slice().reverse().map(function(p){return 'L'+X(p.lv).toFixed(1)+' '+Y(p.lo).toFixed(1);}).join(' ')+' Z',fill:'var(--s1)','fill-opacity':0.14,stroke:'none'}));
    [['s','var(--s2)'],['a','var(--s1)']].forEach(function(z){ svg.appendChild(sv('path',{d:path(z[0]),fill:'none',stroke:z[1],'stroke-width':2,'stroke-linejoin':'round','stroke-linecap':'round'})); });
    svg.appendChild(sv('line',{x1:X(tx),x2:X(tx),y1:m.t,y2:H-m.b,stroke:'var(--line-strong)','stroke-width':1}));
    var far=X(tx)>W*0.6; svg.appendChild(sv('text',{x:X(tx),y:m.t+9,'text-anchor':far?'end':'start',dx:far?-4:4},'現價'));
    var tv=Core.priceAt(M,snFor(sc,S.target,iA),K,sd), lx=X(S.target), right=lx<W*0.62;
    svg.appendChild(sv('circle',{cx:lx,cy:Y(tv),r:5,fill:'var(--s1)',stroke:'var(--surface)','stroke-width':2})); svg.appendChild(sv('text',{x:lx+(right?9:-9),y:Math.max(Y(tv)-8,m.t+22),'text-anchor':right?'start':'end','class':'lbl'},fmtP(tv)));
    var cross=sv('line',{x1:0,x2:0,y1:m.t,y2:H-m.b,stroke:'var(--ink-2)','stroke-width':1,visibility:'hidden'}), dS=sv('circle',{r:4,fill:'var(--s2)',stroke:'var(--surface)','stroke-width':2,visibility:'hidden'}), dA=sv('circle',{r:4,fill:'var(--s1)',stroke:'var(--surface)','stroke-width':2,visibility:'hidden'});
    svg.appendChild(cross); svg.appendChild(dS); svg.appendChild(dA); holder.textContent=''; holder.appendChild(svg);
    G={pts:pts,n:n,X:X,Y:Y,l:m.l,r:m.r,w:W,cross:cross,dA:dA,dS:dS,lab:exact?'現在':sc.text}; if(curJ>=0) show(curJ);
    holder.setAttribute('aria-label',name+' 的價值曲線，下方表格有相同的數字');
  }
  function table(sc){
    var cols=[sc.cps[0]], op=null; sc.cps.forEach(function(x){ if(!op&&/開盤/.test(x.label)) op=x; });
    if(sc.cp.id!=='now'&&sc.cp.id!=='settle') cols.push({id:sc.cp.id,label:sc.text.replace(/（.*/,''),t:sc.cp.t}); if(op&&op.t!==sc.cp.t) cols.push({id:op.id,label:op.label.replace(' 08:45 ',''),t:op.t}); cols.push(sc.cps[sc.cps.length-1]); cols.sort(function(a,b){return a.t-b.t;});
    var key=cols.map(function(c){return c.id+c.label;}).join()+S.target, off=[-1000,-500,-250,0,250,500,1000];
    if(key!==tk){ tk=key; hr.textContent=''; tb.textContent=''; cells=[]; var th=el('th',null,'價位'); th.scope='col'; hr.appendChild(th); cols.forEach(function(c){ var h=el('th',c.t===sc.cp.t?'curcol':null,c.label); h.scope='col'; hr.appendChild(h); });
      off.forEach(function(o){ var rr=el('tr',o===0?'cur':null), cs=[]; rr.appendChild(el('td',null,fmtInt(S.target+o))); cols.forEach(function(c){ var d=el('td',c.t===sc.cp.t?'curcol':null); cs.push(d); rr.appendChild(d); }); cells.push(cs); tb.appendChild(rr); }); }
    off.forEach(function(o,i){ cols.forEach(function(c,j){ put(cells[i][j],fmtP(priceFor(sc,K,sd,S.target+o,c),c.id==='settle')); }); });
  }
  var last=0;
  return {tr:tr,k:K,update:function(sc,r){
    if(!r) return; var M=sc.M, exact=sc.settle, q=(sd==='c'?r.qc:r.qp)||{}, cq=mid(r,sd), cur=cq!=null?fmtQ(cq):'約 '+fmtP(Core.priceAt(M,sc.snNow,K,sd))+'，買賣價差太大', v=exact?Core.intrinsic(S.target,K,sd):Core.priceAt(M,sc.sn,K,sd);
    put(h3,name+'：'+(exact?'結算價 ':'台指期 ')+fmtInt(S.target)+'，'+sc.text);
    if(!sc.C.custom){ fact('買／賣',fmtQ(q.b)+(q.b!=null&&q.bs!=null?'（'+q.bs+' 口）':'')+' ／ '+fmtQ(q.a)+(q.a!=null&&q.as!=null?'（'+q.as+' 口）':''));
      fact('最近成交',q.l!=null&&q.v>0?fmtQ(q.l)+'（'+hms(q.t)+'），共 '+fmtInt(q.v)+' 口':'這個時段還沒有成交'); fact('開／高／低',q.o!=null&&q.v>0?fmtQ(q.o)+' ／ '+fmtQ(q.h)+' ／ '+fmtQ(q.lo):null); }
    if(exact){ fact('結算價值',fmtP(v,true)+'（現在 '+cur+'）'); fact('試算價',null); fact('變化拆解',null); fact('敏感度',null); fact('年化 IV',null); }
    else{
      var sn=sc.sn, bd=Core.band(M,sn,K,sd,v); fact('結算價值',null);
      fact('試算價',fmtP(v)+'，八成區間 '+fmtB(bd.lo)+'–'+fmtB(bd.hi)+'（現在 '+cur+'）');
      var base={mode:'flat',ivMult:sc.C.lvl}, pn=Core.priceAt(M,Core.scenario(M,sc.Fn,sc.nowI,base),K,sd), pA=Core.priceAt(M,Core.scenario(M,sc.fwd(S.target,sc.nowI),sc.nowI,base),K,sd), pB=Core.priceAt(M,Core.scenario(M,sc.F1,sn.i,base),K,sd);
      fact('變化拆解','指數 '+sgn(pA-pn)+'｜時間 '+sgn(pB-pA)+'｜IV '+sgn(v-pB));
      var f=function(l,i){ return i>=M.N?Core.intrinsic(sc.fwd(l,i),K,sd):Core.priceAt(M,snFor(sc,l,i),K,sd); }, up=f(S.target+50,sn.i), dn=f(S.target-50,sn.i), u2=f(S.target+100,sn.i), d2=f(S.target-100,sn.i), o2=opts(sc.C); o2.ivMult*=1.01;
      fact('敏感度','Delta '+sgn((up-dn)/100,2)+'｜台指期每 +100 點 Delta 變 '+sgn((u2-2*v+d2)/100,2)+'｜再過 1 小時 '+sgn(f(S.target,Math.min(sn.i+60,M.N))-v)+' 點｜IV 每 +1% '+sgn(Core.priceAt(M,Core.scenario(M,sc.F1,sn.i,o2),K,sd)-v)+' 點');
      var iv0=annIV(Core.volAt(M,sc.snNow,K),M,sc.nowI), iv1=annIV(Core.volAt(M,sn,K),M,sn.i); fact('年化 IV',isFinite(iv0)&&isFinite(iv1)?'現在 '+iv0.toFixed(1)+'% → 情境 '+iv1.toFixed(1)+'%':null);
    }
    put(h4,name+' 在不同台指期價位的試算價'); put(vsub,(exact?'現在':sc.text)+'的試算價和內含價值，兩條線的距離就是時間價值'); put(l1t,exact?'現在':sc.text);
    var nowMs=Date.now(); if(nowMs-last>480||this.k2!==S.target+sc.cp.id){ last=nowMs; this.k2=S.target+sc.cp.id; curve(sc); table(sc); }
  }};
}

/* ---------- live self-check: an older model, today's futures price, today's quotes ---------- */
var HIST=[], CHK=null, TR=[];
function remember(sc){
  if(sc.C.src!=='live'||sc.C.custom||!Market.isOpen(sc.now)) return; var h=HIST[HIST.length-1];
  if(!h||h.t!==sc.now){ HIST.push({t:sc.now,M:sc.M,tx:sc.C.tx}); if(HIST.length>190) HIST.shift(); }
  var ms=Date.now(), z=TR[TR.length-1]; if(!z||ms-z.ms>=2000){ TR.push({ms:ms,tx:sc.tx,iv:annIV(sc.M.s0,sc.M,0),bs:sc.C.tx-sc.M.F0}); if(TR.length>5400) TR.splice(0,1800); }
}
function check(sc){
  var out=[]; [5,15,30,60,120,180].forEach(function(h){
    var o=null; HIST.forEach(function(x){ if(Math.abs(sc.now-h-x.t)<=(h>=60?2:0)) o=x; }); if(!o) return;
    var M=o.M, i=sc.now-M.tq; if(i>=M.N) return; var F1=M.F0+P.bf*(sc.tx-o.tx)+Core.gapBack(M,i), sn=Core.scenario(M,F1,i,{mode:'model'}), n=0,e=0,b=0,ins=0,m=0,rel=[];
    sc.C.rows.forEach(function(r){                                                         // only the out-of-the-money side: that is where the quotes are tight
      var sd=r.k>=F1?'c':'p', q=mid(r,sd); if(q==null||q<1) return; var z=Math.abs(Math.log(r.k/F1))/sn.sAtm; if(z>3) return;
      var p=Core.priceAt(M,sn,r.k,sd), bd=Core.band(M,sn,r.k,sd,p); m++; if(q>=bd.lo&&q<=bd.hi) ins++; if(z<=1){ n++; e+=Math.abs(p-q); b+=p-q; } else if(q>=2) rel.push(Math.abs(p-q)/q);
    });
    if(n>=6) out.push({h:h,n:n,mae:e/n,bias:b/n,cov:ins/m,m:m,rel:rel.length>=4?Core.median(rel):null,mv:sc.tx-o.tx});
  });
  return out;
}
function paintMon(sc){
  if(!$('monPanel').open) return; var ms=Date.now();
  if(!CHK||ms-CHK.ms>3000){ CHK={ms:ms,rows:check(sc)}; var t=$('chkTable'); t.hidden=!CHK.rows.length; $('chkNote').hidden=!!CHK.rows.length;
    if(CHK.rows.length){ t.textContent=''; var hr=el('tr'); ['幾分鐘前的模型','期間台指期','價平附近平均差','偏差','價外誤差','落在區間內'].forEach(function(h){ var th=el('th',null,h); th.scope='col'; hr.appendChild(th); }); var a=el('thead'); a.appendChild(hr); t.appendChild(a); var b=el('tbody');
      CHK.rows.forEach(function(r){ var tr=el('tr'); [r.h+' 分鐘前',sgn(r.mv,0)+' 點',r.mae.toFixed(1)+' 點',sgn(r.bias)+' 點',r.rel==null?'—':Math.round(r.rel*100)+'%',Math.round(r.cov*100)+'%（'+r.m+' 檔）'].forEach(function(c){ tr.appendChild(el('td',null,c)); }); b.appendChild(tr); }); t.appendChild(b); } }
  if(paintMon.at&&ms-paintMon.at<1500) return; paintMon.at=ms;
  spark('spTx','tx',fmtInt,40,'spTxV'); spark('spIv','iv',function(v){return v.toFixed(1)+'%';},0.8,'spIvV'); spark('spBs','bs',function(v){return fmtInt(v);},16,'spBsV');
}
function spark(id,key,f,minSpan,vid){
  var svg=$(id), W=Math.max(svg.clientWidth||300,200), H=74, pts=TR.filter(function(p){return isFinite(p[key]);}); if(pts.length<2) return;
  var step=Math.max(1,Math.floor(pts.length/260)), use=pts.filter(function(p,i){return i%step===0||i===pts.length-1;}), lo=1e9, hi=-1e9; pts.forEach(function(p){ lo=Math.min(lo,p[key]); hi=Math.max(hi,p[key]); });
  put($(vid),f(pts[pts.length-1][key])+'（'+f(lo)+'–'+f(hi)+'）');
  var c=(lo+hi)/2, sp=Math.max(hi-lo,minSpan), y0=c-sp/2, y1=c+sp/2, t0=use[0].ms, t1=use[use.length-1].ms||t0+1; svg.setAttribute('viewBox','0 0 '+W+' '+H); svg.textContent='';
  function X(m){ return 4+(m-t0)/Math.max(t1-t0,1)*(W-12); } function Y(v){ return 8+(1-(v-y0)/(y1-y0))*(H-28); }
  svg.appendChild(sv('line',{x1:4,x2:W-4,y1:H-18,y2:H-18,stroke:'var(--grid)','stroke-width':1}));
  svg.appendChild(sv('path',{d:use.map(function(p,i){return (i?'L':'M')+X(p.ms).toFixed(1)+' '+Y(p[key]).toFixed(1);}).join(' '),fill:'none',stroke:'var(--s1)','stroke-width':2,'stroke-linejoin':'round','stroke-linecap':'round'}));
  var lp=use[use.length-1]; svg.appendChild(sv('circle',{cx:X(lp.ms),cy:Y(lp[key]),r:3.5,fill:'var(--s1)',stroke:'var(--surface)','stroke-width':1.5}));
  function hm(ms){ var m=Math.floor(ms/60000)+480; return clock(m); } svg.appendChild(sv('text',{x:4,y:H-5},hm(t0))); svg.appendChild(sv('text',{x:W-4,y:H-5,'text-anchor':'end'},hm(t1)));
}

/* ---------- loop ---------- */
function lost(){ var ms=Date.now(); if(!lost.t||ms-lost.s>3000) lost.t=ms; lost.s=ms; return ms-lost.t>12000; }      // true once the search for contracts has gone on for 12 s
function paint(){
  paintTape(); paintChips(); var sc=scene(); paintNotice(sc);
  if(!sc){ var any=L.front; put($('empty'),any?(L.c?'這個契約現在的買賣報價太少，還算不出隱含波動率。換一個契約，或等一下。':lost()?'期交所現在沒有送出選擇權的契約資料，每 5 秒會自動再試一次。':'正在找目前可以交易的契約…'):Feed.st.state==='waiting'?'連不上期交所的行情，正在重試…':'正在向期交所要報價…'); $('empty').hidden=false; $('tq').hidden=true; T.key='';
    if(any&&L.c){ put($('status'),L.c.label+'（'+stamp(L.c.ts)+' 結算）'); ['kvDiff','kvSd','kvDecay','kvIv','kvP','kvOne'].forEach(function(k){ put($(k),'—'); }); $('band').hidden=$('warn').hidden=$('tsNote').hidden=true; ['band','warn','tsNote'].forEach(function(k){ $(k)._t=null; }); } return; }
  paintControls(sc); paintSummary(sc); paintTable(sc); remember(sc); paintMon(sc);
}
var COST=20, frame=0, ZIP=10;                                                                          // running average of one full pass, in milliseconds
function gap(){ return Math.min(Math.max(COST*5,100),600); }                                  // never more than a fifth of the processor
function tick(force){
  var ms=Date.now(); if(document.hidden) return;
  if(S.paused&&!force){ paintLive(); return; }
  if(!force&&ms-L.lastTick<(L.dirty?gap():L.C&&L.C.M?1000:180)) return;
  L.dirty=false; L.lastTick=ms; var t0=performance.now(); try{ if(!S.paused) market(); paint(); fastLane(); }catch(e){ if(!tick.e){ tick.e=1; console.error(e); } } paintLive();
  COST+=(performance.now()-t0-COST)*0.1; PASS.push(ms); if(PASS.length>300) PASS.shift(); paintStats();
}
// The futures price goes to the screen on the very next frame; the rest follows at the pace above.
function onFrame(){ frame=0; if(S.paused||document.hidden) return; if(L.front&&L.tapeDirty){ L.tapeDirty=false; paintTape(); } tick(false); }
function wakeFrame(){ if(!frame) frame=requestAnimationFrame(onFrame); }
Feed.on.quote=function(r,ch){ if(!ch) return; L.dirty=true; if(r.k!=null) L.optAt=Date.now(); if(L.front&&r===L.front.r){ L.tapeDirty=true; L.txAt=Date.now(); } if(!L.C||!L.C.M) L.lastTick=Math.min(L.lastTick,Date.now()-gap()+40); wakeFrame(); };
setInterval(function(){ tick(false); },100);
// What the fast lane asks for: the front future every time; every fifth time also the index, the VIX and the options that matter most
// right now (around the current index, around the target, and the one that is open).
function nearby(){
  var out=[], seen={}, C=L.C; if(!L.sub||!C||!C.M||C.custom) return out;
  function add(v,n){ L.ks.filter(function(k){ return k%100===0||k===v; }).sort(function(a,b){ return Math.abs(a-v)-Math.abs(b-v); }).slice(0,n).forEach(function(k){ if(seen[k]) return; seen[k]=1; out.push(Market.opt(L.sub.pre,k,L.sub.p,'c',L.night),Market.opt(L.sub.pre,k,L.sub.p,'p',L.night)); }); }
  if(S.open) add(S.open.k,1); add(L.Fn,13); add(L.F1,6); return out;
}
function fastPlan(full){
  if(!L.front) return []; var now=nowMin(), a=[L.front.r.sym]; if(L.front.end<=now) a.push(Market.fut(L.front.p,!L.night));   // around an open, watch for the first trade of the new session
  return full?a.concat([Market.spot(L.night),'TAIWANVIX'],nearby()):a;
}
function fastLane(){
  var go=S.fast&&!S.paused&&!document.hidden&&L.front&&Feed.st.state==='open'&&Market.isOpen(nowMin())&&!(L.C&&L.C.custom);
  if(go&&!Fast.running()) Fast.start(fastPlan); else if(!go&&Fast.running()) Fast.stop();
}
// Outside trading hours one snapshot is enough: hang up, and dial again when orders for the next open are being collected.
function lifecycle(){
  var now=nowMin(), open=Market.isOpen(now)||Market.isOpen(now+16), st=Feed.st;
  fastLane(); if(S.paused){ if(st.state!=='idle') Feed.close(); return; }
  if(document.hidden){ if(!lifecycle.h) lifecycle.h=Date.now(); if(Date.now()-lifecycle.h>45000&&st.state!=='idle') Feed.close(); return; }
  lifecycle.h=0;
  if(open){ if(st.state==='idle') Feed.open(); else if(st.state==='open'&&Date.now()-st.lastMsg>20000){ if(Date.now()-st.lastMsg>32000) Feed.kick(); else Feed.refresh(); } }
  else if(st.state==='idle'){ if(!L.front||!L.C) Feed.open(); }
  else if(st.state==='open'&&L.C&&L.C.M&&Date.now()-st.since>25000) Feed.close();
}
setInterval(lifecycle,5000);
document.addEventListener('visibilitychange',function(){ fastLane(); if(!document.hidden&&!S.paused){ lifecycle.h=0; if(Feed.st.state==='waiting'||Feed.st.state==='idle'||Date.now()-Feed.st.lastMsg>15000) Feed.kick(); wakeLock(); L.dirty=true; tick(true); } });
window.addEventListener('online',function(){ if(!S.paused) Feed.kick(); });
window.addEventListener('pageshow',function(e){ if(e.persisted) Feed.kick(); });

/* ---------- actions ---------- */
function setTarget(v){ var a=+$('targetRange').min, b=+$('targetRange').max; v=Math.round(v); if(!isFinite(v)) return; S.target=b>a?Math.min(Math.max(v,a),b):v; save(); paint(); }
function stepTarget(d){ var v=S.target; setTarget(v%50===0?v+d:(d>0?Math.ceil(v/50)*50:Math.floor(v/50)*50)); }
function hold(btn,d){
  var timer=0, rep=0, fired=false; function stop(){ clearTimeout(timer); clearInterval(rep); }
  btn.addEventListener('pointerdown',function(){ fired=false; stop(); timer=setTimeout(function(){ fired=true; rep=setInterval(function(){ stepTarget(d); },70); },420); });
  ['pointerup','pointerleave','pointercancel'].forEach(function(n){ btn.addEventListener(n,stop); });
  btn.addEventListener('click',function(){ if(fired){ fired=false; return; } stepTarget(d); }); btn.addEventListener('contextmenu',function(e){ e.preventDefault(); });
}
hold($('tMinus'),-50); hold($('tPlus'),50); hold($('mMinus'),-50); hold($('mPlus'),50);
['target','target2'].forEach(function(id){
  $(id).addEventListener('input',function(){ var v=+this.value; if(v>=+this.min&&v<=+this.max){ S.target=Math.round(v); save(); paint(); } });
  $(id).addEventListener('change',function(){ setTarget(+this.value||S.target); this.value=S.target; });
  $(id).addEventListener('keydown',function(e){ if(e.key==='Enter') this.blur(); });
});
// Once the control card has scrolled away, a slim copy of the price stepper stays at the top of the screen.
if(window.IntersectionObserver) new IntersectionObserver(function(es){ var e=es[es.length-1]; $('miniBar').hidden=e.isIntersecting||e.boundingClientRect.top>0; },{threshold:0}).observe($('bar'));
$('mbUp').addEventListener('click',function(){ $('bar').scrollIntoView({behavior:RM?'auto':'smooth',block:'center'}); });
$('targetRange').addEventListener('input',function(){ setTarget(+this.value); });
$('whenRange').addEventListener('input',function(){ var sc=scene(); if(!sc) return; var n=Math.min(Math.max(+this.value,0),sc.slots.length-1), t=sc.slots[n]; S.when=n<=0?{k:'now'}:t>=sc.M.ts?{k:'settle'}:{k:'abs',t:t}; paint(); });
$('tNow').addEventListener('click',function(){ if(L.C) setTarget(L.C.custom?L.C.tx:L.last); });
$('txH').addEventListener('click',function(){ if(L.front&&L.front.r.h) setTarget(L.front.r.h); }); $('txL').addEventListener('click',function(){ if(L.front&&L.front.r.lo) setTarget(L.front.r.lo); });
$('liveBtn').addEventListener('click',function(){ if(!S.paused&&(Feed.st.state==='waiting'||Feed.st.state==='idle'&&Market.isOpen(nowMin()))){ Feed.kick(); return; } S.paused=!S.paused; if(!S.paused) Feed.kick(); L.dirty=true; lifecycle(); tick(true); });
Array.prototype.forEach.call($('ivChips').children,function(b){ b.addEventListener('click',function(){ S.ivMode=b.dataset.m; save(); paint(); }); });
$('ivAdj').value=S.ivAdj||''; $('ivAdj').addEventListener('input',function(){ var v=+this.value; S.ivAdj=(this.value.trim()===''||!isFinite(v))?0:Math.min(Math.max(v,-80),300); save(); paint(); });
$('basis').addEventListener('input',function(){ var v=this.value.trim(); S.basisUser=(v===''||!isFinite(+v))?null:+v; paint(); });
$('fast').checked=S.fast; $('fast').addEventListener('change',function(){ S.fast=this.checked; save(); fastLane(); paintStats.at=0; paintStats(); paintLive(); });
$('dense').checked=S.dense; $('dense').addEventListener('change',function(){ S.dense=this.checked; save(); paint(); });
$('monPanel').addEventListener('toggle',function(){ paintMon.at=0; CHK=null; paint(); });
var lock=null; function wakeLock(){ if(!S.wake||document.hidden||!navigator.wakeLock) return; navigator.wakeLock.request('screen').then(function(l){ lock=l; }).catch(function(){}); }
if(navigator.wakeLock){ $('wakeRow').hidden=false; $('wake').checked=S.wake; $('wake').addEventListener('change',function(){ S.wake=this.checked; save(); if(S.wake) wakeLock(); else if(lock){ lock.release(); lock=null; } }); wakeLock(); }
function parseChain(text){
  var rows=[], bad=[], seen={};
  text.split(/\r?\n/).forEach(function(line,i){
    var t=line.trim(); if(!t||t.charAt(0)==='#') return; var p=t.split(/[\s,，;；\t]+/).filter(Boolean);
    function num(s){ if(s==null||/^[-–—]+$/.test(s)) return null; var v=Number(s); return isFinite(v)?v:NaN; }
    var k=num(p[0]), c=num(p[1]), q=num(p[2]); if(!(k>0)||p.length>3||(c!==null&&!(c>=0))||(q!==null&&!(q>=0))||(c===null&&q===null)){ bad.push(i+1); return; }
    if(seen[k]!=null) rows[seen[k]]=[k,c,q]; else { seen[k]=rows.length; rows.push([k,c,q]); }
  });
  return {rows:rows.sort(function(a,b){return a[0]-b[0];}),bad:bad};
}
$('btnApply').addEventListener('click',function(){
  function say(t,err){ var m=$('quoteMsg'); m.textContent=t; m.className='msg'+(err?' err':''); }
  try{
    var p=parseChain($('quoteText').value), tx=parseFloat($('quoteTx').value), tq=Core.parseT($('quoteTq').value), ts=Core.parseT($('quoteTs').value);
    if(p.bad.length) throw new Error('第 '+p.bad.slice(0,5).join('、')+' 行看不懂。每行要是「履約價 Call Put」三個數字。');
    if(!(tx>0)) throw new Error('請填當時的台指期近月價位。'); if(!isFinite(tq)||!isFinite(ts)) throw new Error('請填報價時間和結算時間。');
    var rows=p.rows.map(function(r){ return {k:r[0],c:r[1],p:r[2],qc:null,qp:null}; }), M=Core.buildModel(rows,tq,ts), c={id:'custom',name:'自己貼的',label:'自己貼的',ts:ts};
    L.custom={c:c,C:{id:'custom',custom:true,M:M,tx:tx,tq:tq,rows:rows,src:'live',lvl:1}}; L.chipsDirty=true; S.cid=null; chooseContract('custom'); S.dense=true; $('dense').checked=true; S.open=null; paint();
    say('已用貼上的 '+p.rows.length+' 個履約價重算，選擇權隱含的指數是 '+fmtInt(M.F0)+'。');
  }catch(e){ say(e.message||'算不出來，請檢查報價。',true); }
});
var rz=0; window.addEventListener('resize',function(){ clearTimeout(rz); rz=setTimeout(function(){ if(T.det) T.det.k2=null; paintMon.at=0; paint(); },150); });
(function(){ var t=$('oosTable'), hr=el('tr'), a=el('thead'), b=el('tbody'); FACTS.oosHead.forEach(function(h){ var th=el('th',null,h); th.scope='col'; hr.appendChild(th); }); a.appendChild(hr); t.appendChild(a);
  FACTS.oos.forEach(function(r){ var tr=el('tr'); r.forEach(function(c){ tr.appendChild(el('td',null,c)); }); b.appendChild(tr); }); t.appendChild(b); })();
(function(){
  var now=nowMin(), go=warm&&warm.c&&warm.c.ts>now&&warm.tx>0&&typeof warm.night==='boolean';
  if(go){ L.list=[warm.c]; L.night=warm.night; S.cid=warm.c.id; aim(warm.c,warm.next&&warm.next.ts>now?warm.next:null,warm.tx); L.plan=[L.night,L.center,L.c.id,L.next?L.next.id:''].join('|'); }
  resubscribe(now,go); Feed.open(); paintLive();
  if(window.TXO_DEBUG) window.TXO_DEBUG={L:L,S:S,Feed:Feed,Fast:Fast,Market:Market,Core:Core,P:P,cost:function(){ return COST; },scene:scene,hist:function(){ return HIST; },trace:function(){ return TR; }};   // for the tests
})();
