/* Recovering the part of the averaging window the page did not see.
   Every option series keeps its last trade with its time, so together they sample the past of the future; the gap between
   index and future is a slow random walk tied to what is seen after opening; the put-call parity of today's series ties the sum. */
'use strict';
function cnd(x){ // Hart, as in core.js
  var ax=Math.abs(x),c,b; if(ax>37) c=0; else { var e=Math.exp(-ax*ax/2); if(ax<7.07106781186547){ b=3.52624965998911e-02*ax+0.700383064443688; b=b*ax+6.37396220353165; b=b*ax+33.912866078383; b=b*ax+112.079291497871; b=b*ax+221.213596169931; b=b*ax+220.206867912376; c=e*b; b=8.83883476483184e-02*ax+1.75566716318264; b=b*ax+16.064177579207; b=b*ax+86.7807322029461; b=b*ax+296.564248779674; b=b*ax+637.333633378831; b=b*ax+793.826512519948; b=b*ax+440.413735824752; c=c/b; } else { b=ax+0.65; b=ax+4/b; b=ax+3/b; b=ax+2/b; b=ax+1/b; c=e/b/2.506628274631; } } return x>0?1-c:c; }
function black(F,K,s,c){ if(!(s>1e-12)) return c?Math.max(F-K,0):Math.max(K-F,0); var d1=(Math.log(F/K)+.5*s*s)/s, p=F*cnd(d1)-K*cnd(d1-s); return c?p:p-F+K; }
function impl(p,F,K,c){ if(!(p>(c?Math.max(F-K,0):Math.max(K-F,0))+1e-9)) return null; var lo=1e-6,hi=4; for(var i=0;i<46;i++){ var m=(lo+hi)/2; if(black(F,K,m,c)<p) lo=m; else hi=m; } return (lo+hi)/2; }
function median(a){ var b=a.slice().sort(function(x,y){return x-y;}), n=b.length; return n%2?b[(n-1)/2]:(b[n/2-1]+b[n/2])/2; }

/* Quadratic total-vol smile of one expiry from current prices q=[{k,c,p}] (out-of-the-money side), forward F: {s0,co} with x=ln(K/F)/s0. */
function smile(q,F,s0){
  var co=[s0,0,0], xs, ys, i, it, r;
  for(it=0;it<3;it++){
    xs=[]; ys=[];
    q.forEach(function(o){ if((o.k>=F)===!!o.c && Math.abs(Math.log(o.k/F))<3.2*s0 && o.p>1){ var s=impl(o.p,F,o.k,o.c); if(s) { xs.push(Math.log(o.k/F)/s0); ys.push(s); } } });
    if(xs.length<6) return null;
    var w=xs.map(function(){return 1;});
    for(var k=0;k<5;k++){
      var a=[[0,0,0,0],[0,0,0,0],[0,0,0,0]];
      for(i=0;i<xs.length;i++){ var b=[1,xs[i],xs[i]*xs[i]]; for(r=0;r<3;r++){ for(var c=0;c<3;c++) a[r][c]+=w[i]*b[r]*b[c]; a[r][3]+=w[i]*b[r]*ys[i]; } }
      for(r=0;r<3;r++) a[r][r]+=1e-9;
      for(r=0;r<3;r++){ for(var m=r+1;m<3;m++){ var f=a[m][r]/a[r][r]; for(c=r;c<4;c++) a[m][c]-=f*a[r][c]; } }
      co=[0,0,0]; for(r=2;r>=0;r--){ var s1=a[r][3]; for(c=r+1;c<3;c++) s1-=a[r][c]*co[c]; co[r]=s1/a[r][r]; }
      var e=xs.map(function(x,j){ return Math.abs(ys[j]-(co[0]+co[1]*x+co[2]*x*x)); }), md=median(e)+1e-6;
      w=e.map(function(z){ return 1/Math.sqrt(1+Math.pow(z/(1.5*md),2)); });
    }
    if(!(co[0]>1e-4)) return null; s0=co[0];
  }
  return {s0:s0,co:co};
}

/* The filter.  Steps i=start..n-1 are the 5-second samples (i=0 is 13:00:05).  o: {n0,n,T,R,iv,exps,prints,fut(i),X(i),par:[{n,f}],P} */
function recover(o){
  var P=o.P, N=6, x=[0,0,0,0,0,0], C=[], i, r, c, start=-60, by={}, H, used=0;   // state: future, vol level, sum of the unseen part, slow gap, fast gap, option-implied drift
  for(r=0;r<N;r++){ C.push([0,0,0,0,0,0]); }
  C[0][0]=500*500; C[1][1]=P.v0*P.v0; C[3][3]=300*300; C[4][4]=P.su*P.su; C[5][5]=P.sd*P.sd;
  var sig=P.kx*o.T*o.iv/Math.sqrt(252*3420), qx=sig*sig, qv=P.qv*P.qv, qb=P.qb*P.qb, ru=P.ru, qu=P.su*P.su*(1-ru*ru), rd=P.rd, qd=P.sd*P.sd*(1-rd*rd);
  function upd(h,e,Rn,hard){           // scalar measurement: h·x observed with innovation e and noise Rn; outliers are widened
    var g=[0,0,0,0,0,0], S=Rn; for(r=0;r<N;r++){ var s=0; for(c=0;c<N;c++) s+=C[r][c]*h[c]; g[r]=s; } for(r=0;r<N;r++) S+=h[r]*g[r];
    if(!hard&&e*e>P.ol*S){ S+=e*e/P.ol*2; }
    for(r=0;r<N;r++) x[r]+=g[r]*e/S; for(r=0;r<N;r++) for(c=0;c<N;c++) C[r][c]-=g[r]*g[c]/S;
  }
  o.prints.forEach(function(p){ var s=Math.ceil(p.t/5)-1; if(s>=start&&s<o.n) (by[s]=by[s]||[]).push(p); });
  var ow={}; (o.own||[]).forEach(function(p){ var s=Math.ceil(p.t/5)-1; if(s>=0&&s<o.n0) (ow[s]=ow[s]||[]).push(p); });
  var par={}; (o.par||[]).forEach(function(p){ par[p.n]=p.f; }); var seen=0;
  for(i=start;i<o.n;i++){
    if(i>start){ // transition
      C[0][0]+=qx; C[1][1]+=qv; var cv=P.rho*Math.sqrt(qx*qv); C[0][1]+=cv; C[1][0]+=cv; C[3][3]+=qb;
      x[4]*=ru; for(c=0;c<N;c++){ C[4][c]*=ru; C[c][4]*=ru; } C[4][4]+=qu; x[5]*=rd; for(c=0;c<N;c++){ C[5][c]*=rd; C[c][5]*=rd; } C[5][5]+=qd;
    }
    (by[i]||[]).forEach(function(p){
      var z=o.exps[p.e]; if(!z) return; var vs=Math.min(1,Math.pow(P.uv/Math.max(z.U,.5),.45)), xi=x[0], vi=x[1], pr=function(a,b){ var F=z.F0+a*P.bf, s=z.s0*Math.exp(b*vs+P.g*(a*P.bf/z.F0)/z.s0), u=Math.log(p.k/F)/s, q=z.co[0]+z.co[1]*u+z.co[2]*u*u; return black(F,p.k,s/z.s0*Math.min(Math.max(q,.4*z.s0),3*z.s0),p.c); };
      var Rn=P.a*p.p+P.c, d, w, p0; Rn*=Rn;
      for(var it=0;it<3;it++){ p0=pr(xi,vi); d=(pr(xi+10,vi)-pr(xi-10,vi))/20; w=(pr(xi,vi+.01)-pr(xi,vi-.01))/.02; var e=p.p-p0+d*(xi-x[0])+w*(vi-x[1]), S=d*d*C[0][0]+2*d*w*C[0][1]+w*w*C[1][1]+Rn; xi=x[0]+(C[0][0]*d+C[0][1]*w)*e/S; vi=x[1]+(C[1][0]*d+C[1][1]*w)*e/S; }
      if(Math.abs(d)<P.dmin) return; used++; upd([d,w,0,0,0,0],p.p-p0+d*(xi-x[0])+w*(vi-x[1]),Rn);
    });
    if(i>=0&&i<o.n0){ // the unseen sample joins the sum: H += x+b+u
      x[2]+=x[0]+x[3]+x[4]; var row=[]; for(c=0;c<N;c++) row[c]=C[0][c]+C[3][c]+C[4][c]; var add=row[0]+row[3]+row[4], cc=C[2][2]+2*row[2]+add; for(c=0;c<N;c++){ if(c!==2){ C[2][c]+=row[c]; C[c][2]=C[2][c]; } } C[2][2]=cc;
    }
    if(i>=0&&i<o.n0) (ow[i]||[]).forEach(function(p){ // today's series: its forward is (sum so far + rest at the fair index + drift)/301
      var L=301-(i+1), s=o.sE*Math.pow(L/(301-o.n0),1.5), h=[L/301,0,1/301,L/301,0,L/301], F0=o.R+(x[2]+L*(x[0]+x[3]+x[5]))/301, d=(black(F0+3,p.k,s,p.c)-black(F0-3,p.k,s,p.c))/6; if(Math.abs(d)<P.odm) return;
      var Rn=Math.pow(P.oa*p.p+P.oc,2)+Math.pow(P.ov*black(F0,F0,s,true)*4*Math.abs(d)*(1-Math.abs(d)),2); used++; upd(h.map(function(z){return z*d;}),p.p-black(F0,p.k,s,p.c),Rn);
    });
    if(i>=o.n0){
      var f=o.fut(i), X=o.X(i); if(f!=null) upd([1,0,0,0,0,0],f-o.T-x[0],P.rt*P.rt);
      if(X!=null){ upd([1,0,0,1,1,0],X-o.R-x[0]-x[3]-x[4],P.se*P.se); seen+=X-o.R; }
      var n=i+1; if(par[n]!=null){ var L=301-n; upd([L,0,1,L,0,L],301*(par[n]-o.R)-seen-(x[2]+L*(x[0]+x[3]+x[5])),Math.pow(301*P.rp,2),P.hard); }
    }
  }
  return {mean:o.R+x[2]/o.n0, sd:Math.sqrt(Math.max(C[2][2],0))/o.n0, x:x, used:used};
}
if(typeof module!=='undefined') module.exports={cnd:cnd,black:black,impl:impl,median:median,smile:smile,recover:recover};
