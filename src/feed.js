/* ==== FEED:BEGIN  live quotes from the push channel of the exchange's own quote site ====
   The browser connects straight to wss://mis.taifex.com.tw. A subscription answers with a full snapshot of every symbol
   (mode 1) and then with the fields that change. Nothing is stored or relayed by this page. */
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
           '134':['k',num],'143':['t',String],'144':['d',String],'145':['st',String],'222':['exp',String],'404':['v',cnt],'257':['tp',num],'880':['tt',String]};
  function setState(s,err){ if(st.state!==s){ st.state=s; st.since=Date.now(); } if(err!=null) st.lastErr=err; on.state(s); }
  function apply(m){
    var sym=m.quote&&m.quote.symbol, val=m.quote&&m.quote.values; if(!sym||!val) return;
    var r=q[sym]||(q[sym]={sym:sym}), ch=null, k;
    if(String(m.mode)==='1') r.snap=st.lastSnap=Date.now();
    for(k in val){ var f=MAP[k]; if(!f) continue; var x=f[1](val[k]); if(r[f[0]]!==x){ r[f[0]]=x; (ch||(ch={}))[f[0]]=1; } }
    r.at=Date.now();
    on.quote(r,ch,m.mode);
  }
  function onMessage(ev){
    var d=ev.data, now=Date.now(); st.lastMsg=now; st.total++; st.bytes+=d.length||0;
    var sec=Math.floor(now/1000), b=buckets[buckets.length-1]; if(!b||b.s!==sec){ buckets.push(b={s:sec,n:0}); if(buckets.length>12) buckets.shift(); } b.n++;
    var m; try{ m=JSON.parse(d); }catch(e){ return; }
    if(m.type==='quote') apply(m);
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
  function subscribe(list){ want=list.slice(); push(); }
  function refresh(){ if(ws&&ws.readyState===1) ws.send(JSON.stringify({type:'refresh'})); }
  function rate(){                                  // messages per second over the last ten full seconds
    var now=Math.floor(Date.now()/1000), n=0; buckets.forEach(function(b){ if(b.s<now&&b.s>=now-10) n+=b.n; }); return n/10;
  }
  return {q:q, on:on, st:st, open:open, close:close, kick:kick, subscribe:subscribe, refresh:refresh, rate:rate, get:function(s){ return q[s]||null; }, want:function(){ return want; }};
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
    function val(r){ var t=stamp(r,night); return Core.calib(r.b,r.a,t!=null&&ref!=null&&ref-t<=3?r.l:null); }
    var out=[]; ks.forEach(function(k){
      var a=Feed.get(opt(c.pre,k,c.p,'c',night)), b=Feed.get(opt(c.pre,k,c.p,'p',night)); if(!a&&!b) return;
      a=a||{}; b=b||{}; out.push({k:k, c:val(a), p:val(b), qc:a, qp:b});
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
  return {futures:futures, front:front, preopen:preopen, settled:settled, price:price, probes:probes, contracts:contracts, strikes:strikes, chain:chain, rows:rows, isOpen:isOpen, nextOpen:nextOpen, stamp:stamp, spot:spot, dayNo:dayNo, opt:opt, fut:fut, ym:ym};
})();
/* ==== FEED:END ==== */
