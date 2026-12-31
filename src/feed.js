/* ==== FEED:BEGIN  live quotes from the push channel of the exchange's own quote site ====
   The browser connects straight to wss://mis.taifex.com.tw. A subscription is answered at once with a full snapshot of every symbol
   (mode 1); after that the server sends a digest of the fields that changed, every five seconds, to all clients at the same moment.
   Nothing is stored or relayed by this page. Fast (below) asks for a handful of symbols in between. */
/* What a symbol says by itself: its strike and the last trading day of its month or week. Until 2026-12-22 at least, the exchange sent both
   with every option (fields 134 and 222); on 2026-12-31 it no longer did, so they are read from the code and the trading calendar. */
var Code=(function(){
  var RULE={'1':[3,1],'2':[3,2],O:[3,3],'4':[3,4],'5':[3,5],U:[5,1],V:[5,2],X:[5,3],Y:[5,4],Z:[5,5],F:[3,3]}, memo={};      // weekday, and which one of the month
  function expiry(kind,month,digit){
    var key=kind+month+'/'+digit; if(memo[key]!==undefined) return memo[key];
    var y=new Date(Date.now()+288e5).getUTCFullYear(); y+=(digit-y%10+15)%10-5;                // the year ending in this digit that is closest to now
    var first=Date.UTC(y,month,1)/864e5, r=RULE[kind], d=first+(r[0]-new Date(first*864e5).getUTCDay()+7)%7+7*(r[1]-1);
    if(new Date(d*864e5).getUTCMonth()!==month) return memo[key]=null;                         // no fifth one in this month
    for(var i=0;i<20&&!Core.isTday(d);i++) d++;                                                // a holiday moves it to the next trading day
    return memo[key]=new Date(d*864e5).toISOString().slice(0,10).replace(/-/g,'');
  }
  function read(sym){
    var m=/^TX([1245OUVXYZF])(\d{5})?([A-X])(\d)-[A-Z]$/.exec(sym); if(!m||(m[1]==='F')===!!m[2]) return null;
    return {k:m[2]?+m[2]:null,exp:expiry(m[1],(m[3].charCodeAt(0)-65)%12,+m[4])};
  }
  return {read:read,expiry:expiry};
})();
var Feed=(function(){
  var URL_=(typeof window!=='undefined'&&window.TXO_WS_URL)||'wss://mis.taifex.com.tw/futures/rt/websocket';
  var q={}, ws=null, want=[], sentKey='', on={quote:function(){},state:function(){},reset:function(){}};
  var st={state:'idle',since:Date.now(),lastMsg:0,lastErr:'',tries:0,total:0,bytes:0,opened:0,lastSnap:0}, buckets=[], timer=0, wantOpen=false;

  function num(v){                                  // prices: empty, zero and the 99999 family all mean "no price"
    var x=parseFloat(v); if(!isFinite(x)||x<=0) return null;
    return /^9{5,}(\.0+)?$/.test(String(v))?null:x;
  }
  function cnt(v){ var x=parseFloat(v); return isFinite(x)&&x>=0?x:null; }
  var MAP={'101':['b',num],'102':['a',num],'113':['bs',cnt],'114':['as',cnt],'125':['l',num],'126':['o',num],'129':['ref',num],'130':['h',num],'131':['lo',num],
           '143':['t',String],'144':['d',String],'145':['st',String],'404':['v',cnt],'257':['tp',num],'880':['tt',String]};
  function setState(s,err){ if(st.state!==s){ st.state=s; st.since=Date.now(); } if(err!=null) st.lastErr=err; on.state(s); }
  function apply(m,own){
    var sym=m.quote&&m.quote.symbol, val=m.quote&&m.quote.values; if(!sym||!val) return null;
    var r=q[sym], ch=null, k, snap=String(m.mode)==='1'; if(!r){ var c=Code.read(sym)||{}; r=q[sym]={sym:sym,k:c.k!=null?c.k:null,exp:c.exp||null}; ch={k:1,exp:1}; }
    if(val['222']&&r.exp!==String(val['222'])){ r.exp=String(val['222']); (ch||(ch={})).exp=1; }           // the exchange's own date wins when it is there
    if(snap){                                       // a snapshot is complete: whatever it leaves out does not exist (any more)
      r.snap=Date.now(); if(own) st.lastSnap=r.snap;
      for(k in MAP) if(!(k in val)&&r[MAP[k][0]]!=null){ r[MAP[k][0]]=null; (ch||(ch={}))[MAP[k][0]]=1; }
    }
    for(k in val){ var f=MAP[k]; if(!f) continue; var x=f[1](val[k]); if(r[f[0]]!==x){ r[f[0]]=x; (ch||(ch={}))[f[0]]=1; } }
    r.at=Date.now();
    on.quote(r,ch,m.mode,own); return r;
  }
  function onMessage(ev){
    var d=ev.data, now=Date.now(); st.lastMsg=now; st.total++; st.bytes+=d.length||0;
    var sec=Math.floor(now/1000), b=buckets[buckets.length-1]; if(!b||b.s!==sec){ buckets.push(b={s:sec,n:0}); if(buckets.length>12) buckets.shift(); } b.n++;
    var m; try{ m=JSON.parse(d); }catch(e){ return; }
    if(m.type==='quote') apply(m,true);
    else if(m.type==='changeDate'){ delete q[m.symbol]; on.reset(m.symbol,m.date); }
    else if(m.type==='changeSource'){ sentKey=''; push(); }
  }
  function push(force){
    if(!ws||ws.readyState!==1) return;
    var key=want.join(','); if(!force&&key===sentKey) return;
    sentKey=key; ws.send(JSON.stringify({type:'subscribe',symbols:want}));
  }
  function open(){
    wantOpen=true; clearTimeout(timer);
    if(ws&&ws.readyState<2) return;
    setState('connecting'); sentKey='';
    var s; try{ s=new WebSocket(URL_); }catch(e){ return retry(String(e.message||e)); }
    ws=s; var guard=setTimeout(function(){ if(s.readyState===0){ try{ s.close(); }catch(e){} if(ws===s){ ws=null; retry('連線逾時'); } } },12000);
    s.onopen=function(){ clearTimeout(guard); if(ws!==s) return; st.opened++; st.lastMsg=Date.now(); setState('open',''); push(true); };
    s.onmessage=function(ev){ if(ws===s){ st.tries=0; onMessage(ev); } };
    s.onclose=function(ev){ clearTimeout(guard); if(ws!==s) return; ws=null; if(wantOpen) retry('連線中斷（'+(ev.code||'')+'）'); else setState('idle'); };
    s.onerror=function(){};
  }
  function retry(why){
    if(!wantOpen) return setState('idle');
    st.tries++; setState('waiting',why);
    var wait=Math.min(30000,700*Math.pow(1.9,Math.min(st.tries,8)))*(0.75+Math.random()*0.5);
    st.nextTry=Date.now()+wait; clearTimeout(timer); timer=setTimeout(open,wait);
  }
  function close(){ wantOpen=false; clearTimeout(timer); var s=ws; ws=null; if(s){ try{ s.close(); }catch(e){} } setState('idle'); }
  function kick(){ st.tries=0; var s=ws; ws=null; if(s){ try{ s.close(); }catch(e){} } open(); }
  // The same list again means that the last answer was not enough: ask for the snapshots once more.
  function subscribe(list){ want=list.slice(); if(ws&&ws.readyState===1&&want.length&&want.join(',')===sentKey) refresh(); else push(); }
  function refresh(){ if(ws&&ws.readyState===1) ws.send(JSON.stringify({type:'refresh'})); }
  function rate(){                                  // messages per second over the last ten full seconds
    var now=Math.floor(Date.now()/1000), n=0; buckets.forEach(function(b){ if(b.s<now&&b.s>=now-10) n+=b.n; }); return n/10;
  }
  return {q:q, on:on, st:st, url:URL_, apply:apply, open:open, close:close, kick:kick, subscribe:subscribe, refresh:refresh, rate:rate, get:function(s){ return q[s]||null; }, want:function(){ return want; }};
})();

/* The fast lane: a second, small connection that asks for the newest values instead of waiting for the digest. The server's copy of the
   futures book changes four or five times a second and its last-trade price once a second, so asking more often than this brings nothing.
   One question at a time; it slows down when answers are late, and gives way to the five-second digest when the server objects. */
var Fast=(function(){
  var GAP=200, FULL=5, base=GAP, ws=null, on=false, n=0, gap=GAP, good=0, sent=0, sym=null, waiting=false, guard=0, next=0, closes=[], plan=null, hits=[];
  var st={state:'off',rtt:null,lastMsg:0,total:0,bytes:0,until:0};
  function start(p,every){ plan=p; base=every||GAP; if(on) return; if(Date.now()<st.until) return; on=true; open(); }
  function stop(){ on=false; clearTimeout(guard); clearTimeout(next); waiting=false; var s=ws; ws=null; if(s){ try{ s.close(); }catch(e){} } st.state='off'; hits=[]; }
  function open(){
    if(!on||ws) return; var s; try{ s=new WebSocket(Feed.url); }catch(e){ return lost(); }
    ws=s; st.state='connecting'; s.onopen=function(){ if(ws!==s) return; st.state='on'; n=0; gap=base; ask(); };
    s.onmessage=function(ev){ if(ws===s) take(ev.data); }; s.onclose=function(){ if(ws!==s) return; ws=null; waiting=false; clearTimeout(guard); if(on) lost(); }; s.onerror=function(){};
  }
  // Closed. If the main connection went too, it was the network. If only this one goes, three times within three minutes, the server
  // does not want to be asked this often: leave it alone for ten minutes.
  function lost(){
    st.state='waiting'; clearTimeout(next); next=setTimeout(function(){
      if(!on) return; var now=Date.now();
      if(Feed.st.state==='open'&&now-Feed.st.since>5000){
        closes=closes.filter(function(t){ return now-t<180000; }); closes.push(now);
        if(closes.length>=3){ st.until=now+600000; closes=[]; stop(); st.state='rest'; return; }
      }
      open();
    },2500+1500*closes.length);
  }
  function ask(){
    if(!on||!ws||ws.readyState!==1) return; var list=plan(n%FULL===0); if(!list||!list.length){ next=setTimeout(ask,500); return; }
    n++; sym=list[0]; sent=performance.now(); waiting=true; ws.send(JSON.stringify({type:'subscribe',symbols:list})); clearTimeout(guard); guard=setTimeout(late,2500);
  }
  function late(){ good=0; gap=Math.min(gap*2,5000); waiting=false; ask(); }
  function take(d){
    st.lastMsg=Date.now(); st.total++; st.bytes+=d.length||0; var m; try{ m=JSON.parse(d); }catch(e){ return; } if(m.type!=='quote') return; Feed.apply(m,false);
    if(!waiting||m.quote.symbol!==sym||String(m.mode)!=='1') return;
    waiting=false; clearTimeout(guard); var ms=performance.now()-sent; st.rtt=st.rtt==null?ms:st.rtt+(ms-st.rtt)*0.1; hits.push(st.lastMsg); if(hits.length>60) hits.shift();
    if(++good>=20&&gap>base){ gap=Math.max(base,gap/2); good=0; } clearTimeout(next); next=setTimeout(ask,Math.max(gap-ms,40));
  }
  function rate(){ var now=Date.now(), c=0; hits.forEach(function(t){ if(now-t<=5000) c++; }); return c<2?0:Math.min(1000/base,c/Math.min(5,(now-hits[0])/1000+0.1)); }
  return {st:st, start:start, stop:stop, rate:rate, running:function(){ return on; }};
})();

/* What to subscribe to: symbol names, sessions, contract discovery. Symbol = product + strike + month letter + year digit + session suffix. */
var Market=(function(){
  var CALL='ABCDEFGHIJKL', PUT='MNOPQRSTUVWX';
  var PRE=[['TX1','W1'],['TX2','W2'],['TXO','月選'],['TX4','W4'],['TX5','W5'],['TXU','F1'],['TXV','F2'],['TXX','F3'],['TXY','F4'],['TXZ','F5']];
  function pad(n,w){ n=String(n); while(n.length<w) n='0'+n; return n; }
  function ym(now,add){ var d=new Date(now*60000), y=d.getUTCFullYear(), m=d.getUTCMonth()+add; y+=Math.floor(m/12); m=((m%12)+12)%12; return {m:m,y:y%10,yy:y}; }
  function fut(p,night){ return 'TXF'+CALL[p.m]+p.y+(night?'-M':'-F'); }
  function spot(night){ return night?'TXF-P':'TXF-S'; }
  function opt(pre,k,p,cp,night){ return pre+pad(k,5)+(cp==='c'?CALL:PUT)[p.m]+p.y+(night?'-N':'-O'); }
  function dayNo(s){ return Date.UTC(+s.slice(0,4),+s.slice(4,6)-1,+s.slice(6,8))/86400000; }
  // Wall-clock minute of the last trade. A night session keeps the date on which it opened.
  function stamp(r,night){
    if(!r||!r.d||!r.t||r.t.length<6||!/^\d+$/.test(r.t)) return null;
    var m=(+r.t.slice(0,2))*60+(+r.t.slice(2,4)); return dayNo(r.d)*1440+m+(night&&m<720?1440:0);
  }
  function sessionEnd(r,night){ return r&&r.d? dayNo(r.d)*1440+(night?1740:825) : null; }   // 05:00 the next day, or 13:45
  // Order collection before an open (status 1 or 2): the exchange publishes the price at which the book would match now.
  function preopen(p){ var x=null; [false,true].forEach(function(n){ var r=Feed.get(fut(p,n)); if(r&&(r.st==='1'||r.st==='2')&&r.tp!=null) x={price:r.tp,t:r.tt,night:n}; }); return x; }
  function isOpen(now){ var d=Math.floor(now/1440), m=now-d*1440; return (Core.isTday(d)&&((m>=525&&m<825)||m>=900))||(m<300&&Core.isTday(d-1)); }
  function nextOpen(now){ for(var i=1;i<15*1440;i++) if(isOpen(now+i)) return now+i; return null; }
  function futures(now){ var out=[]; for(var i=0;i<3;i++){ var p=ym(now,i); out.push(fut(p,false),fut(p,true)); } return out.concat([spot(false),spot(true),'TAIWANVIX']); }
  // The front month is the first one that has not settled; the live session is the one that traded last.
  function front(now){
    var best=null;
    for(var i=0;i<3&&!best;i++){
      var p=ym(now,i), a=Feed.get(fut(p,false)), b=Feed.get(fut(p,true)), any=a||b; if(!any||!any.exp) continue;
      if(dayNo(any.exp)*1440+810<=now) continue;
      var sa=stamp(a,false), sb=stamp(b,true); if(sa==null&&sb==null) continue;
      var night=sb!=null&&(sa==null||sb>sa); best={p:p,night:night,r:night?b:a,stamp:night?sb:sa,end:sessionEnd(night?b:a,night),exp:any.exp};
    }
    return best;
  }
  // The book moves several times a second, the last trade is refreshed once a second: calculations use the middle of the book.
  function mid(r){ return r&&r.b!=null&&r.a!=null&&r.a>=r.b&&r.a-r.b<=30?(r.a+r.b)/2:price(r); }
  function price(r){ if(!r) return null; if(r.l!=null&&(r.b==null||r.a==null||r.a-r.b>10||(r.l>=r.b&&r.l<=r.a))) return r.l; return r.b!=null&&r.a!=null?(r.a+r.b)/2:r.l; }
  function probes(now,tx,night){
    var ks={}, out=[]; [500,1000].forEach(function(s){ ks[Math.round(tx/s)*s]=1; });
    for(var i=0;i<4;i++){ var p=ym(now,i); PRE.forEach(function(x){ Object.keys(ks).forEach(function(k){ out.push(opt(x[0],+k,p,'c',night)); }); }); }
    return out;
  }
  function contracts(now){
    var by={}, out=[];
    Object.keys(Feed.q).forEach(function(s){
      var r=Feed.q[s], m=/^(TX[1245OUVXYZ])(\d{5})([A-X])(\d)-([ON])$/.exec(s); if(!m||!r.exp) return;
      var L=m[3], mi=CALL.indexOf(L); if(mi<0) mi=PUT.indexOf(L); var id=m[1]+mi+m[4]; if(by[id]) return; by[id]=1;
      var ts=dayNo(r.exp)*1440+810; if(ts<=now) return;
      var name=PRE.filter(function(x){return x[0]===m[1];})[0][1];
      out.push({id:id,pre:m[1],p:{m:mi,y:+m[4]},name:name,ts:ts,label:name+' '+(+r.exp.slice(4,6))+'/'+(+r.exp.slice(6,8))});
    });
    return out.sort(function(a,b){return a.ts-b.ts;});
  }
  function strikes(c,tx,half){
    var out=[], h=half||0.13, lo=Math.ceil(tx*(1-h)/100)*100, hi=Math.floor(tx*(1+h)/100)*100, fine=Math.min(h,0.075), k;
    for(k=lo;k<=hi;k+=50) if(k%100===0||(!half&&Math.abs(k/tx-1)<=fine)) out.push(k);
    return out;
  }
  function chain(c,ks,night){ var out=[]; ks.forEach(function(k){ out.push(opt(c.pre,k,c.p,'c',night),opt(c.pre,k,c.p,'p',night)); }); return out; }
  // A wide quote falls back on its last trade, but only a trade from the last three minutes says anything about now.
  function rows(c,ks,night,ref){
    // Deep in-the-money quotes can be a hundred points wide; their middle says nothing, so it is not shown as the current price.
    function tight(r){ if(r.a==null||r.b==null||r.a<r.b) return false; var m=(r.a+r.b)/2; return r.a-r.b<=Math.max(0.1*m,3*Core.tickOf(m)); }
    function wd(r){ return r.a!=null&&r.b!=null?Math.max(r.a-r.b,Core.tickOf(r.a)):null; }
    function val(r){ var t=stamp(r,night); return Core.calib(r.b,r.a,t!=null&&ref!=null&&ref-t<=3?r.l:null); }
    var out=[]; ks.forEach(function(k){
      var a=Feed.get(opt(c.pre,k,c.p,'c',night)), b=Feed.get(opt(c.pre,k,c.p,'p',night)); if(!a&&!b) return;
      a=a||{}; b=b||{}; out.push({k:k, c:val(a), p:val(b), wc:wd(a), wp:wd(b), nc:tight(a), np:tight(b), qc:a, qp:b});
    }); return out;
  }
  // Yesterday's settlement prices are the reference price of every series, traded or not: a complete smile as of the last day-session close.
  function settled(c,ks,night,tx){
    var rows=[], d=null; ks.forEach(function(k){
      var a=Feed.get(opt(c.pre,k,c.p,'c',night)), b=Feed.get(opt(c.pre,k,c.p,'p',night)); if(!a||!b||a.ref==null||b.ref==null) return;
      if(Math.abs(k/tx-1)<0.1&&Math.min(a.ref,b.ref)>=0.5) rows.push({k:k,c:a.ref,p:b.ref}); if(a.d) d=dayNo(a.d);
    });
    if(d==null||rows.length<8) return null; if(!night) do d--; while(!Core.isTday(d));
    return {rows:rows,tq:d*1440+825};
  }
  return {futures:futures, front:front, preopen:preopen, settled:settled, price:price, mid:mid, probes:probes, contracts:contracts, strikes:strikes, chain:chain, rows:rows, isOpen:isOpen, nextOpen:nextOpen, stamp:stamp, spot:spot, dayNo:dayNo, opt:opt, fut:fut, ym:ym};
})();
/* ==== FEED:END ==== */
