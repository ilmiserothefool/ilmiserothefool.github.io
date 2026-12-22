/* ==== CORE:BEGIN (pure functions; cross-checked against an independent Python implementation) ==== */
var Core=(function(){
  var dayW=new Float64Array(1440), nightW=new Float64Array(1440), HOL={}, dstCache={};
  Object.keys(CLOCK.bins).forEach(function(k){
    var q=k.split(','), a=+q[1], b=+q[2], arr=q[0]==='D'?dayW:nightW;
    for(var m=a;m<b;m++) arr[m]=CLOCK.bins[k];
  });
  (CLOCK.holidays||[]).forEach(function(s){ HOL[Date.UTC(+s.slice(0,4),+s.slice(5,7)-1,+s.slice(8,10))/86400000]=1; });

  // Cumulative normal distribution (Hart's double-precision algorithm).
  function cnd(x){
    var ax=Math.abs(x), c, b;
    if(ax>37){ c=0; }
    else{
      var e=Math.exp(-ax*ax/2);
      if(ax<7.07106781186547){
        b=3.52624965998911e-02*ax+0.700383064443688;
        b=b*ax+6.37396220353165; b=b*ax+33.912866078383; b=b*ax+112.079291497871;
        b=b*ax+221.213596169931; b=b*ax+220.206867912376;
        c=e*b;
        b=8.83883476483184e-02*ax+1.75566716318264;
        b=b*ax+16.064177579207; b=b*ax+86.7807322029461; b=b*ax+296.564248779674;
        b=b*ax+637.333633378831; b=b*ax+793.826512519948; b=b*ax+440.413735824752;
        c=c/b;
      }else{
        b=ax+0.65; b=ax+4/b; b=ax+3/b; b=ax+2/b; b=ax+1/b;
        c=e/b/2.506628274631;
      }
    }
    return x>0?1-c:c;
  }
  function intrinsic(F,K,cp){ return cp==='c'?Math.max(F-K,0):Math.max(K-F,0); }
  // Undiscounted Black-76 with total volatility s = sigma * sqrt(T).
  function black(F,K,s,cp){
    if(!(s>1e-12)) return intrinsic(F,K,cp);
    var d1=(Math.log(F/K)+0.5*s*s)/s, d2=d1-s;
    return cp==='c'? F*cnd(d1)-K*cnd(d2) : K*cnd(-d2)-F*cnd(-d1);
  }
  function impliedS(price,F,K,cp){
    if(!(price>intrinsic(F,K,cp)+1e-9)) return null;
    var lo=1e-7, hi=5;
    if(black(F,K,hi,cp)<price) return null;
    for(var i=0;i<60;i++){ var mid=(lo+hi)/2; if(black(F,K,mid,cp)<price) lo=mid; else hi=mid; }
    return (lo+hi)/2;
  }
  function median(a){
    var b=a.slice().sort(function(x,y){return x-y;}), n=b.length;
    return n%2? b[(n-1)/2] : (b[n/2-1]+b[n/2])/2;
  }
  function tickOf(p){ return p<10?0.1: p<50?0.5: p<500?1: p<1000?5: 10; }
  function roundTick(p){ if(!(p>=0.05)) return 0; var t=tickOf(p); return +(Math.round(p/t)*t).toFixed(1); }
  // Best estimate of the current price from a quote: the mid when the spread is tight, else a last trade inside the spread.
  function calib(bid,ask,last){
    if(bid>0&&ask>0&&ask>=bid){
      var mid=(bid+ask)/2;
      if(ask-bid<=Math.max(0.25*mid,3*tickOf(mid))) return mid;
      if(last!=null&&last>=bid&&last<=ask) return last;
    }
    return null;
  }
  // Times are naive wall-clock minutes (Taipei), so no time-zone arithmetic is involved.
  function parseT(str){
    var m=/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(str||'');
    if(!m) return NaN;
    return Date.UTC(+m[1],+m[2]-1,+m[3],+m[4],+m[5])/60000;
  }
  function dow(d){ return ((d%7)+4)%7; }                       // 0 = Sunday
  function isTday(d){ var w=dow(d); return w>=1&&w<=5&&!HOL[d]; }
  // US daylight time: second Sunday of March to first Sunday of November. It moves the US open by an hour in Taipei time.
  function usDst(d){
    if(dstCache[d]!=null) return dstCache[d];
    var y=new Date(d*86400000).getUTCFullYear(), i, n=0, mar=0, nov=0;
    for(i=1;i<=31;i++){ if(new Date(Date.UTC(y,2,i)).getUTCDay()===0&&++n===2){ mar=Date.UTC(y,2,i)/86400000; break; } }
    for(i=1;i<=30;i++){ if(new Date(Date.UTC(y,10,i)).getUTCDay()===0){ nov=Date.UTC(y,10,i)/86400000; break; } }
    return (dstCache[d]=(d>=mar&&d<nov));
  }
  // Trading hours only: day session 08:45-13:45, night session 15:00-05:00 (opened on a trading day).
  function tradable(t){
    var d=Math.floor(t/1440), m=t-d*1440;
    if((m>=525&&m<=825)||m>=900) return isTday(d);
    if(m<=300) return isTday(d-1);
    return false;
  }
  // Variance clock: weight of one minute relative to an average day-session minute.
  function weightAt(t){
    var d=Math.floor(t/1440), m=t-d*1440, T=isTday(d), Pv=isTday(d-1);
    if(T&&m>=525&&m<825) return dayW[m];
    if((T&&m>=900)||(Pv&&m<300)){
      var est=!usDst(m>=900?d:d-1), mm=m;                      // the night profile is stored in US-summer-time alignment
      if(est){ if(m>=1140||m<300) mm=(m-60+1440)%1440; else if(m>=1080) mm=1070; }
      return nightW[mm];
    }
    if(T&&m>=825&&m<900) return CLOCK.gap_dn;
    if(T&&Pv&&m>=300&&m<525) return CLOCK.gap_nd*P.gapNdMult;
    var w=CLOCK.long, et=t-(usDst(d)?720:780), ed=Math.floor(et/1440), em=et-ed*1440, ew=dow(ed);
    if(ew>=1&&ew<=5&&em>=570&&em<960) w+=P.usClosedUnits*60/390;   // a US cash session inside a Taiwan holiday closure
    return w;
  }
  // Cumulative clock over absolute minutes, built once and shared by every model on the page.
  var CC={a:0,b:-1,cum:null};
  function cumTo(a,b){
    if(!CC.cum||a<CC.a||b>CC.b){
      var a0=Math.floor(Math.min(a,CC.cum?CC.a:a)/1440)*1440, b0=Math.max(b,CC.b)+2880, n=b0-a0, c=new Float64Array(n+1);
      for(var i=0;i<n;i++) c[i+1]=c[i]+weightAt(a0+i)/60;
      CC={a:a0,b:b0,cum:c};
    }
    return CC;
  }
  // The index level a series implies: strike + call - put. Quotes that carry their bid-ask spread (wc, wp) count by how tight they are;
  // prices without a spread (settlement prices, typed quotes) count equally.
  function parity(rows){
    var both=rows.filter(function(r){return r.c!=null&&r.p!=null;}); if(both.length<3) return null;
    function lvl(r){ return r.k+r.c-r.p; }
    var F=median(both.map(lvl)), near=both.filter(function(r){return Math.abs(r.k-F)<=Math.max(0.02*F,400);}); if(near.length<4) return F;
    if(!near.every(function(r){return r.wc>0&&r.wp>0;})) return median(near.map(lvl));
    var z=near.map(function(r){ return {v:lvl(r),w:1/(r.wc+r.wp)}; }).sort(function(a,b){return a.v-b.v;}), T=0, s=0, m=0, i, a=0, b=0;
    z.forEach(function(e){ T+=e.w; }); for(i=0;i<z.length;i++){ s+=z[i].w; if(s>=T/2){ m=z[i].v; break; } }          // weighted median, then a mean of what lies near it
    z.forEach(function(e){ if(Math.abs(e.v-m)*e.w<=1.5){ a+=e.v*e.w*e.w; b+=e.w*e.w; } });
    return a/b;
  }
  function buildModel(rows,tq,ts,F0fix){
    if(!(ts>tq)) throw new Error('結算時間要晚於報價時間。');
    if(ts-tq>60*24*120) throw new Error('報價時間和結算時間相隔太久，請確認日期。');
    var both=rows.filter(function(r){return r.c!=null&&r.p!=null;});
    if(both.length<3) throw new Error('至少要有 3 個履約價同時有 Call 和 Put 的價格。');
    var F0=F0fix||parity(rows);
    var ks=rows.map(function(r){return r.k;}).sort(function(a,b){return a-b;}), dK=Infinity, i;
    for(i=1;i<ks.length;i++) dK=Math.min(dK,ks[i]-ks[i-1]);
    var pts=[];
    rows.forEach(function(r){
      var tvc=r.c==null?null:r.c-Math.max(F0-r.k,0), tvp=r.p==null?null:r.p-Math.max(r.k-F0,0), tv=null, sp=null;
      if(Math.abs(r.k-F0)<=dK/2){
        var cand=[tvc,tvp].filter(function(x){return x!=null;});
        if(cand.length) tv=cand.reduce(function(a,b){return a+b;},0)/cand.length; if(r.wc>0&&r.wp>0) sp=(r.wc+r.wp)/2;
      }else if(r.k<F0){ tv=tvp!=null?tvp:tvc; sp=tvp!=null?r.wp:r.wc; }
      else{ tv=tvc!=null?tvc:tvp; sp=tvc!=null?r.wc:r.wp; }
      if(tv==null||!(tv>0)) return;
      var s=impliedS(tv,F0,r.k,r.k>=F0?'c':'p');
      if(!(s&&s<4.9)) return; var w=1;                        // weight: inverse square of the half-spread, expressed in total vol
      if(sp>0){ var d1=(Math.log(F0/r.k)+0.5*s*s)/s, ds=0.5*sp/(F0*Math.exp(-0.5*d1*d1)/2.506628274631); w=1/(ds*ds+1e-7); }
      pts.push({x:Math.log(r.k/F0),s:s,w:w});
    });
    if(pts.length<3) throw new Error('可用的報價太少，算不出隱含波動率。');
    pts.sort(function(a,b){return a.x-b.x;});
    var dx=[]; for(i=1;i<pts.length;i++) dx.push(pts[i].x-pts[i-1].x);
    var h=2.5*median(dx);
    // Local-linear smoothing of total vol across log-moneyness; flat outside the quoted strikes.
    function ll(x){
      x=Math.min(Math.max(x,pts[0].x),pts[pts.length-1].x);
      var S0=0,S1=0,S2=0,T0=0,T1=0;
      for(var j=0;j<pts.length;j++){
        var d=pts[j].x-x, w=pts[j].w*Math.exp(-0.5*(d/h)*(d/h));
        S0+=w; S1+=w*d; S2+=w*d*d; T0+=w*pts[j].s; T1+=w*d*pts[j].s;
      }
      var den=S0*S2-S1*S1;
      if(!(Math.abs(den)>1e-30)) return [T0/S0,0];
      return [(S2*T0-S1*T1)/den,(S0*T1-S1*T0)/den];
    }
    var s0=ll(0)[0], skew=(ll(s0)[0]-ll(-s0)[0])/(2*s0);       // skew measured one standard deviation either side
    var N=Math.round(ts-tq), cc=cumTo(tq,ts), cum=cc.cum, off=tq-cc.a;
    // Remaining variance. The settlement price averages the index every five seconds from 13:00 to 13:25 plus the closing value (301 numbers), so
    // that stretch counts one third, shrinks with the cube of the time left in it, and next to nothing is open after 13:25.
    function C(i){ return cum[off+i]; }
    function rem0(i){ var ws=Math.max(N-30,0), we=Math.max(N-5,0), pre=i<ws?C(ws)-C(i):0, tin=Math.min(Math.max(i,ws),we), r=(we-tin)/25; return pre+r*r*(C(we)-C(tin))/3; }
    function rem(i){ i=Math.min(Math.max(Math.round(i),0),N); return rem0(i)+(P.kappa-1)*rem0(Math.max(i,N-60)); }
    var U0=rem(0);
    return {near:Math.min(Math.max((12-(ts-tq)/1440)/4,0),1), F0:F0, s0:s0, skew:skew, h:h, pts:pts, tq:tq, ts:ts, N:N, U0:U0, dK:dK, rem:rem,
      sAt:function(x){ return ll(x)[0]; },
      sHat:function(K){ return ll(Math.log(K/F0))[0]; },
      frac:function(i){ return rem(i)/U0; }};
  }
  // Clock variance still open at minute tq in the settlement average of minute ts (13:30 of its day), without the last-hour factor.
  function openVar(tq,ts){
    var cc=cumTo(Math.floor(tq),ts), C=function(t){ var j=Math.floor(t), a=cc.cum[j-cc.a]; return a+(cc.cum[j+1-cc.a]-a)*(t-j); }, ws=ts-30, we=ts-5, t=Math.min(Math.max(tq,ws),we), r=(we-t)/25;
    return (tq<ws?C(ws)-C(tq):0)+r*r*(C(we)-C(t))/3;
  }
  // Two small, steady habits of the at-the-money level (log), on top of clock and response: it is firmer after the opens and sags towards the
  // closes, and part of what it gained or lost since the last settlement prices (M.ds) fades again. Measured on the last week before expiry;
  // a test on contracts 7 to 40 days out says it stops helping after about ten days, so it is phased out between day 8 and day 12 (M.near).
  function levelOf(M){ return Math.log(M.s0/Math.sqrt(M.U0)); }
  function rhythm(t){
    var k=P.rk, v=P.rv; if(!k) return 0; var m=((Math.round(t)%1440)+1440)%1440, x=m>=525&&m<=825?m-525:m>=900?m-500:m+940, j; if(x<=k[0]) return v[0];
    for(j=1;j<k.length;j++) if(x<=k[j]) return v[j-1]+(v[j]-v[j-1])*(x-k[j-1])/(k[j]-k[j-1]); return v[v.length-1];
  }
  function habit(M,i){ return P.rk?M.near*(rhythm(M.tq+i)-rhythm(M.tq)+(M.ds||0)*(P.fade[0]*(1-Math.exp(-i/60))+P.fade[1]*(1-Math.exp(-i/960)))):0; }
  // Likewise for the gap between the future and this series: of its change since the last settlement prices (M.dg, points) about 7 % comes back
  // within an hour or two and most of the rest over a day.
  function gapBack(M,i){ return P.gap&&M.dg?M.near*M.dg*(P.gap[0]*(1-Math.exp(-i/60))+P.gap[1]*(1-Math.exp(-i/960))):0; }
  // One scenario: the contract's forward is at F1, i minutes after the quote.
  // The at-the-money level follows the clock and a measured response to the size of the move (in standard deviations).
  function scenario(M,F1,i,opt){
    opt=opt||{}; i=Math.min(Math.max(Math.round(i),0),M.N);
    var frac=Math.max(M.rem(i)/M.U0,1e-9), uRaw=Math.log(F1/M.F0)/M.s0, u=Math.min(Math.max(uRaw,-3),3);
    var flat=opt.mode==='flat', resp=flat?0:(P.g1+P.gb*M.skew)*u+P.g2*u*u, hab=flat?0:habit(M,i);
    return {F1:F1, i:i, frac:frac, u:u, uRaw:uRaw, resp:resp, hab:hab, sAtm:M.s0*Math.sqrt(frac)*Math.exp(resp+hab)*(opt.ivMult||1),
      wear:flat?0:Math.min(-Math.log(frac),2.5), fl:flat||!P.floor?0:P.floor[0]*(1-Math.exp(-i/P.floor[2]))*Math.min((M.N-i)/15,1)};
  }
  // The smile keeps its shape in standardised moneyness: distance from the forward measured in at-the-money standard deviations.
  // As time runs down the call side gains on the middle and the put side holds: a slight tilt per unit of clock used up.
  function volAt(M,sn,K){
    var x=Math.log(K/sn.F1), v=sn.sAtm*M.sAt(x*M.s0/sn.sAtm)/M.s0; if(!sn.wear||!P.tilt) return v;
    var z=Math.min(Math.max(x/sn.sAtm,-3),3); return v*Math.exp(sn.wear*(z>0?P.tilt[1]:P.tilt[0])*z);
  }
  // Far strikes never trade as cheap as a formula says while there is time left; the floor is about half a point and gone at five points and up.
  function tail(sn,p){ return sn.fl?sn.fl*Math.exp(-p/P.floor[1]):0; }
  function priceAt(M,sn,K,cp){ var p=black(sn.F1,K,volAt(M,sn,K),cp); return p+tail(sn,p); }
  function aOfH(h){
    var HS=P.HS, tab=P.aTab, hh=Math.max(h,15), lh=Math.log(hh), v=tab[tab.length-1], j;
    if(hh<=HS[0]) v=tab[0];
    else for(j=1;j<HS.length;j++){ if(hh<=HS[j]){ var a=Math.log(HS[j-1]), b=Math.log(HS[j]); v=tab[j-1]+(tab[j]-tab[j-1])*(lh-a)/(b-a); break; } }
    return v*Math.sqrt(Math.min(h,15)/15);
  }
  // Horizon factor of the band, interpolated in log time (flat outside the measured 15 minutes to 48 hours).
  function muOfH(h){
    var HS=P.HS, m=P.mu, j; if(h<=HS[0]) return m[0]; if(h>=HS[HS.length-1]) return m[m.length-1];
    for(j=1;j<HS.length;j++) if(h<=HS[j]){ var a=Math.log(HS[j-1]), b=Math.log(HS[j]); return m[j-1]+(m[j]-m[j-1])*(Math.log(h)-a)/(b-a); }
  }
  // P10-P90 band: uncertainty of the at-the-money level and of the futures-to-forward mapping, repriced through the option,
  // then scaled by multipliers calibrated on walk-forward errors.
  function band(M,sn,K,cp,p){
    var h=Math.max(sn.i,5), hx=                                  // anything sooner than five minutes gets the five-minute uncertainty: live quotes jump about that much
      Math.max(Math.min(sn.i,M.N)-Math.max(0,M.N-285),0)/60;
    var sy=Math.sqrt(Math.pow(aOfH(h),2)+P.cL*Math.log(1/sn.frac)+P.cu*sn.u*sn.u);
    var sb=Math.sqrt(P.b0*P.b0*Math.min(h,15)/15+P.b1*P.b1*(h/60+(P.bx2-1)*hx))*M.F0;
    var q=1.2816, s1=volAt(M,sn,K);
    var b0=black(sn.F1,K,s1,cp), upV=black(sn.F1,K,s1*Math.exp(q*sy),cp)-b0, dnV=b0-black(sn.F1,K,s1*Math.exp(-q*sy),cp);
    var pu=black(sn.F1+q*sb,K,s1,cp)-b0, pd=black(sn.F1-q*sb,K,s1,cp)-b0;
    var upB=Math.max(pu,pd,0), dnB=Math.max(-Math.min(pu,pd),0), nz=Math.max(0.01*p,0.3);
    var lo=Math.max(p-Math.sqrt(dnV*dnV+dnB*dnB+nz*nz),0), hi=p+Math.sqrt(upV*upV+upB*upB+nz*nz);
    var tte=(M.N-sn.i)/60, au=Math.abs(sn.u), bu=au<P.UB[0]?0:au<P.UB[1]?1:au<P.UB[2]?2:3, bt=tte<P.TB[0]?0:tte<P.TB[1]?1:2, lam=P.lam[bu][bt]*muOfH(h);
    return {lo:Math.max(p-lam*(p-lo),0), hi:p+lam*(hi-p), sy:sy, sb:sb, lam:lam};
  }
  return {cnd:cnd, black:black, intrinsic:intrinsic, impliedS:impliedS, median:median, parseT:parseT, calib:calib, tickOf:tickOf, roundTick:roundTick,
          isTday:isTday, usDst:usDst, dow:dow, tradable:tradable, weightAt:weightAt, parity:parity, buildModel:buildModel, openVar:openVar, levelOf:levelOf, rhythm:rhythm, gapBack:gapBack, scenario:scenario, volAt:volAt, priceAt:priceAt, aOfH:aOfH, muOfH:muOfH, band:band};
})();
/* ==== CORE:END ==== */
