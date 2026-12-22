/* ==== PATH:BEGIN  index samples the page did not see (pure functions; backtest in research/settle) ====
   Every option series keeps the price and time of its last trade, so a late visitor still finds trades spread over the past minutes.
   Each one says where the future stood at that moment. The index follows the future (90 % of a short move) plus a slowly wandering gap,
   which is seen from opening on, and today's series adds the sum: its forward is (samples so far + what is left at the index level) / 301. One filter combines it all. */
var Path=(function(){
  // Physical starting values. A search on 12 settlement days found nothing that was better on the 11 days after them.
  var Q={kx:0.8,qv:0.0015,rho:-0.3,v0:0.05,uv:5,g:-0.08,bf:0.97,a:0.02,c:1.5,dmin:0.35,ol:12,rt:2.5,qb:3.3,su:15,ru:0.85,se:15.5,sd:25,rd:0.985,rp:7,odm:0.2,oa:0.015,oc:2,ov:0.15,sf:12,be:0.9};
  var N=6, NS=300, ALL=301, START=-60;
  function black(F,K,s,c){ return Core.black(F,K,s,c?'c':'p'); }
  /* Quadratic smile of total volatility from current out-of-the-money prices q=[{k,c,p}], x=ln(K/F)/s0; outliers count less. */
  function smile(q,F,s0){
    var co=[s0,0,0], it, k, i, r, c;
    for(it=0;it<3;it++){
      var xs=[], ys=[]; q.forEach(function(o){ if((o.k>=F)!==!!o.c||!(o.p>1)||Math.abs(Math.log(o.k/F))>=3.2*s0) return; var s=Core.impliedS(o.p,F,o.k,o.c?'c':'p'); if(s){ xs.push(Math.log(o.k/F)/s0); ys.push(s); } });
      if(xs.length<6) return null; var w=xs.map(function(){ return 1; });
      for(k=0;k<5;k++){
        var a=[[1e-9,0,0,0],[0,1e-9,0,0],[0,0,1e-9,0]];
        for(i=0;i<xs.length;i++){ var b=[1,xs[i],xs[i]*xs[i]]; for(r=0;r<3;r++){ for(c=0;c<3;c++) a[r][c]+=w[i]*b[r]*b[c]; a[r][3]+=w[i]*b[r]*ys[i]; } }
        for(r=0;r<3;r++) for(var m=r+1;m<3;m++){ var f=a[m][r]/a[r][r]; for(c=r;c<4;c++) a[m][c]-=f*a[r][c]; }
        for(r=2;r>=0;r--){ var s1=a[r][3]; for(c=r+1;c<3;c++) s1-=a[r][c]*co[c]; co[r]=s1/a[r][r]; }
        var e=xs.map(function(x,j){ return Math.abs(ys[j]-(co[0]+co[1]*x+co[2]*x*x)); }), md=Core.median(e)+1e-6; w=e.map(function(z){ return 1/Math.sqrt(1+Math.pow(z/(1.5*md),2)); });
      }
      if(!(co[0]>1e-4)) return null; s0=co[0]; co=co.slice();
    }
    return {s0:s0,co:co};
  }
  /* o: n steps so far (step i is 13:00:05+5i s; from 300 on the sum is complete), X[i] index or null, T[i] future or null, T0 and R reference
     levels of future and index, iv annual volatility, prints=[{t seconds after 13:00,k,c,p,z}] with z={F0,s0,co,U,x0} the expiry's state at the
     scan (x0 its future minus T0), own=[{t,k,c,p,s,n}] trades of today's series with its total volatility s at step n, par=[{n,f,r}] parity.
     Returns the mean of the unseen samples and its standard error. */
  function recover(o){
    var P=o.P||Q, x=[0,0,0,0,0,0], C=[], i, r, c, u=0, used=0, seen=0, by={}, ow={}, par={};      // state: future, option vol level, sum of the unseen samples, slow gap, fast gap, drift the options price in
    for(r=0;r<N;r++) C.push([0,0,0,0,0,0]); C[0][0]=250000; C[1][1]=P.v0*P.v0; C[3][3]=90000; C[4][4]=P.su*P.su; C[5][5]=P.sd*P.sd;
    var qx=Math.pow(P.kx*o.T0*o.iv,2)/(252*3420), qv=P.qv*P.qv, cv=P.rho*Math.sqrt(qx*qv), qb=P.qb*P.qb, qu=P.su*P.su*(1-P.ru*P.ru), qd=P.sd*P.sd*(1-P.rd*P.rd);
    function upd(h,e,Rn){ var g=[], S=Rn, a, b; for(a=0;a<N;a++){ var s=0; for(b=0;b<N;b++) s+=C[a][b]*h[b]; g[a]=s; } for(a=0;a<N;a++) S+=h[a]*g[a]; if(e*e>P.ol*S) S+=e*e/P.ol*2; for(a=0;a<N;a++) x[a]+=g[a]*e/S; for(a=0;a<N;a++) for(b=0;b<N;b++) C[a][b]-=g[a]*g[b]/S; }
    function step(t){ return Math.ceil(t/5)-1; }
    (o.prints||[]).forEach(function(p){ var s=step(p.t); if(s>=START&&s<o.n) (by[s]=by[s]||[]).push(p); });
    (o.own||[]).forEach(function(p){ var s=step(p.t); if(s>=0&&s<Math.min(o.n,NS)&&o.X[s]==null) (ow[s]=ow[s]||[]).push(p); });
    (o.par||[]).forEach(function(p){ par[p.n]=p; });
    function other(p){
      var z=p.z, x0=z.x0||0, vs=Math.min(1,Math.pow(P.uv/Math.max(z.U,0.5),0.45)), xi=x[0], vi=x[1], R=Math.pow(P.a*p.p+P.c,2), d, w, p0, e, S, it;
      function pr(a,b){ var df=(a-x0)*P.bf, F=z.F0+df, s=z.s0*Math.exp(b*vs+P.g*(df/z.F0)/z.s0), m=Math.log(p.k/F)/s, y=z.co[0]+z.co[1]*m+z.co[2]*m*m; return black(F,p.k,s/z.s0*Math.min(Math.max(y,0.4*z.s0),3*z.s0),p.c); }
      for(it=0;it<3;it++){ p0=pr(xi,vi); d=(pr(xi+10,vi)-pr(xi-10,vi))/20; w=(pr(xi,vi+0.01)-pr(xi,vi-0.01))/0.02; e=p.p-p0+d*(xi-x[0])+w*(vi-x[1]); S=d*d*C[0][0]+2*d*w*C[0][1]+w*w*C[1][1]+R; xi=x[0]+(C[0][0]*d+C[0][1]*w)*e/S; vi=x[1]+(C[1][0]*d+C[1][1]*w)*e/S; }
      if(Math.abs(d)<P.dmin) return; used++; upd([d,w,0,0,0,0],p.p-p0+d*(xi-x[0])+w*(vi-x[1]),R);
    }
    function mine(p){                               // a trade of today's series at step i
      var L=ALL-(i+1), s=p.s*Math.pow(L/Math.max(ALL-p.n,1),1.5), F=o.R+(x[2]+seen+L*(P.be*x[0]+x[3]+x[5]))/ALL, d=(black(F+3,p.k,s,p.c)-black(F-3,p.k,s,p.c))/6; if(Math.abs(d)<P.odm) return;
      var R=Math.pow(P.oa*p.p+P.oc,2)+Math.pow(P.ov*black(F,F,s,true)*4*Math.abs(d)*(1-Math.abs(d)),2); used++; upd([P.be*L/ALL*d,0,d/ALL,L/ALL*d,0,L/ALL*d],p.p-black(F,p.k,s,p.c),R);
    }
    for(i=START;i<o.n;i++){
      if(i>START){ C[0][0]+=qx; C[1][1]+=qv; C[0][1]+=cv; C[1][0]+=cv; C[3][3]+=qb; x[4]*=P.ru; x[5]*=P.rd; for(c=0;c<N;c++){ C[4][c]*=P.ru; C[5][c]*=P.rd; } for(c=0;c<N;c++){ C[c][4]*=P.ru; C[c][5]*=P.rd; } C[4][4]+=qu; C[5][5]+=qd; }
      if(by[i]) by[i].forEach(other);
      var inside=i>=0&&i<NS, X=inside?o.X[i]:null, f=i>=0&&o.T?o.T[i]:null;
      if(inside&&X==null){                          // the unseen sample joins the sum
        u++; x[2]+=P.be*x[0]+x[3]+x[4]; var row=[]; for(c=0;c<N;c++) row[c]=P.be*C[0][c]+C[3][c]+C[4][c]; var v=C[2][2]+2*row[2]+P.be*row[0]+row[3]+row[4]; for(c=0;c<N;c++) if(c!==2) C[2][c]=C[c][2]=C[2][c]+row[c]; C[2][2]=v;
        if(ow[i]) ow[i].forEach(mine);
      }
      if(f!=null) upd([1,0,0,0,0,0],f-o.T0-x[0],P.rt*P.rt);
      if(X!=null){ upd([P.be,0,0,1,1,0],X-o.R-P.be*x[0]-x[3]-x[4],P.se*P.se); seen+=X-o.R; }
      var y=par[i+1]; if(y){ var L=ALL-Math.min(i+1,NS); upd([P.be*L,0,1,L,0,L],ALL*(y.f-o.R)-seen-(x[2]+L*(P.be*x[0]+x[3]+x[5])),Math.pow(ALL*(y.r||P.rp),2)); }
    }
    return u?{mean:o.R+x[2]/u,sd:Math.sqrt(Math.max(C[2][2],0)/u/u+P.sf*P.sf),u:u,used:used}:null;
  }
  return {smile:smile,recover:recover,Q:Q};
})();
/* ==== PATH:END ==== */
