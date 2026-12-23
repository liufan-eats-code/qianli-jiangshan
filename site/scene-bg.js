/* 代码山水底图（P6）—— 由 tools/scene/build_scene_bg.py 从 tools/scene/scene.src.js 生成，勿手改本文件。
   纯 Canvas 2D，无图片、无外链、无随机数（种子随机），输入相同则逐像素一致。
   对外只暴露 window.QL_SCENE = { W, H, render(ctx, vw, vh) }。 */
(function(){
'use strict';
var q=0;
var TAU=Math.PI*2, W=4096, H=1462;
var clamp=function(v,a,b){return v<a?a:(v>b?b:v)};
var smooth01=function(t){t=clamp(t,0,1);return t*t*(3-2*t)};
function hash1(i,s){var n=Math.imul(i|0,374761393)^Math.imul(s|0,668265263);n=Math.imul(n^(n>>>13),1274126177);return ((n^(n>>>16))>>>0)/4294967295}
function vnoise(x,s){var i=Math.floor(x),f=x-i,a=hash1(i,s),b=hash1(i+1,s),u=f*f*(3-2*f);return a+(b-a)*u}
function fbm(x,s,o){var v=0,a=.5,fr=1;o=o||4;for(var i=0;i<o;i++){v+=a*vnoise(x*fr,s+i*37);a*=.5;fr*=2}return v}
function mkRng(seed){var a=seed>>>0;return function(){a|=0;a=a+0x6D2B79F5|0;var t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return ((t^t>>>14)>>>0)/4294967296}}
var SUN={xp:62.1,yp:28.0,r:84};

/* ===== 千里江山图 · 纯代码青绿山水 v7 =====
   只依赖全局: TAU,W,H,clamp,smooth01,hash1,vnoise,fbm,mkRng,SUN
   世界坐标 4096 x 1462, 入口 scScene(ctx,vw,vh)  */
var SC_RGB={},SC_BLOB={},SC_NOISE=null;
function scC(h){var v=SC_RGB[h];if(v)return v;var n=parseInt(h.slice(1),16);v=[(n>>16)&255,(n>>8)&255,n&255];SC_RGB[h]=v;return v}
function scR(h,a){var c=scC(h);return 'rgba('+c[0]+','+c[1]+','+c[2]+','+a+')'}
function scNewC(w,h){
  try{
    if(typeof OffscreenCanvas!=='undefined')return new OffscreenCanvas(w,h);
    if(typeof document!=='undefined'){var cv=document.createElement('canvas');cv.width=w;cv.height=h;return cv}
    if(typeof createCanvas==='function')return createCanvas(w,h);
    if(typeof require==='function'){var m=require('@napi-rs/canvas');if(m&&m.createCanvas)return m.createCanvas(w,h)}
  }catch(e){}
  return null;
}
/* 柔边色斑贴图（缓存） */
function scBTex(hex){
  var t=SC_BLOB[hex];if(t!==undefined)return t;
  var c=scNewC(128,128);if(!c){SC_BLOB[hex]=null;return null}
  var g=c.getContext('2d'),R=64;
  var rg=g.createRadialGradient(R,R,0,R,R,R);
  rg.addColorStop(0,scR(hex,1));rg.addColorStop(.30,scR(hex,.82));rg.addColorStop(.55,scR(hex,.48));
  rg.addColorStop(.78,scR(hex,.18));rg.addColorStop(1,scR(hex,0));
  g.fillStyle=rg;g.fillRect(0,0,128,128);
  SC_BLOB[hex]=c;return c;
}
function scBlob(x,hex,cx,cy,rx,ry,a){
  var t=scBTex(hex);if(!t)return;
  x.globalAlpha=a;x.drawImage(t,cx-rx,cy-ry,rx*2,ry*2);x.globalAlpha=1;
}
function scBlobRot(x,hex,cx,cy,rx,ry,a,rot){
  var t=scBTex(hex);if(!t)return;
  x.save();x.globalAlpha=a;x.translate(cx,cy);x.rotate(rot);x.drawImage(t,-rx,-ry,rx*2,ry*2);x.restore();
}
function scEll(x,cx,cy,rx,ry,fill){
  x.save();x.translate(cx,cy);x.scale(1,Math.max(.03,ry/rx));x.beginPath();x.arc(0,0,rx,0,TAU);x.fillStyle=fill;x.fill();x.restore();
}

/* ================= 实体层（每个意象一个独立图层，可动可拖）=================
   entities 按注册顺序绘制（顺序=遮挡关系）。每个实体自带 box（世界坐标包围盒）、
   res（缓存倍率）与 paint(g)：paint 用世界坐标作画，逐帧只贴缓存位图。 */
var SC_ENT=[], SC_SPR={}, SC_PINES=[], SC_BUILT=false;
function scEnt(id,kind,label,box,res,paint){
  SC_ENT.push({id:id,kind:kind,label:label,box:box,res:res||1,paint:paint});
}
function scEntSprite(e){
  if(SC_SPR[e.id])return SC_SPR[e.id];
  var bx=e.box,bw=bx[2]-bx[0],bh=bx[3]-bx[1];
  if(!(bw>1&&bh>1))return null;
  var rw=Math.max(1,Math.round(bw*e.res)),rh=Math.max(1,Math.round(bh*e.res));
  var c=scNewC(rw,rh);if(!c)return null;
  var g=c.getContext('2d');
  g.setTransform(rw/bw,0,0,rh/bh,-bx[0]*rw/bw,-bx[1]*rh/bh);
  try{e.paint(g)}catch(err){}
  SC_SPR[e.id]=c;return c;
}
function scPineRec(tx,ty,h){ SC_PINES.push([tx,ty,h]); }

/* ---------- 山脊线 ---------- */
function scRidge(o){
  var ct=o.ctrl, sd=o.seed||1, jag=(o.jag===undefined?.26:o.jag), base=o.base;
  var x0=Math.max(0,ct[0][0]), x1=Math.min(1,ct[ct.length-1][0]);
  var n=Math.max(40,Math.round((x1-x0)*W/(o.step||4)));
  var pts=new Array(n+1), ymin=base, j=0;
  for(var i=0;i<=n;i++){
    var u=i/n, xf=x0+(x1-x0)*u;
    while(j<ct.length-2 && xf>ct[j+1][0]) j++;
    var a=ct[j], b=ct[j+1], t=(xf-a[0])/(b[0]-a[0]); t=t<0?0:t>1?1:t;
    var top=a[1]+(b[1]-a[1])*t;
    var dl=(base-top)*H*(o.tf===undefined?1.15:o.tf),dm=1e9;
    if(x0>.001)dm=Math.min(dm,xf*W-x0*W);
    if(x1<.999)dm=Math.min(dm,x1*W-xf*W);
    if(dm<dl){var kk=smooth01(dm/dl);top=base-(base-top)*kk}
    var hh=base-top;
    var w0=fbm(xf*6.5+sd*2.71,sd+9,3)-.5;
    var w1=fbm(xf*22+sd*7.13,sd,4)-.5, w2=fbm(xf*78+sd*3.31,sd+5,3)-.5;
    var y=top-(w0*jag*.62+w1*jag*1.10+w2*jag*.18)*hh;
    if(o.sharp){ var sa=Math.abs(w1)*2; y=top-(w0*jag*.55+(sa*.55+sa*sa*.45)*jag*1.0+w2*jag*.26)*hh; y=y*.55+top*.45-0.0; }
    var cj=(o.cliff===undefined?0:o.cliff);
    if(cj>0){
      /* 峭壁台地：低频噪声阶梯化，制造折面与陡坎 */
      var qv=fbm(xf*4.6+sd*1.31,sd+21,2);
      var qq=Math.round(qv*6)/6;
      var qv2=fbm(xf*11.3+sd*2.7,sd+33,2);
      var qq2=Math.round(qv2*4)/4;
      y+=(qq-qv)*hh*cj*1.15+(qq2-qv2)*hh*cj*.30;
      if(y<.02) y=.02;
    }
    if(o.peaks){
      if(!o._pk){ var rq=mkRng(sd*97+3); o._pk=[];
        for(var pq=0;pq<o.peaks;pq++){
          var hw0=.008+rq()*.010, np=3+((rq()*3)|0);
          var xc0=x0+(x1-x0)*(.06+rq()*.88);
          for(var pz=0;pz<np;pz++)
            o._pk.push([xc0+(pz-(np-1)/2)*hw0*(1.2+rq()*.9), hw0*W/H*(.5+rq()*.55), hw0*(.75+rq()*.7)]);
        }
      }
      for(var pq2=0;pq2<o._pk.length;pq2++){
        var q0=o._pk[pq2], dxq=Math.abs(xf-q0[0]);
        if(dxq<q0[2]){ var tp0=top-q0[1], yq=tp0+(base-tp0)*(dxq/q0[2]);
          yq+=(fbm(xf*60+sd*3.1,sd+17,2)-.5)*q0[1]*1.1;
          if(yq<y) y=yq; }
      }
    }
    if(y<.015)y=.015;
    pts[i]=[x0*W+(x1-x0)*W*u, y*H];
    if(y<ymin)ymin=y;
  }
  /* 去毛刺：对含尖峰的山脊做两点平滑，避免细针状尖刺 */
  if(o.sharp){
    for(var sp=0;sp<4;sp++){
      for(i=1;i<n;i++){ var sm=(pts[i-1][1]+pts[i][1]*2+pts[i+1][1])*.25; pts[i][1]=pts[i][1]*.30+sm*.70; }
    }
    ymin=base; for(i=0;i<=n;i++){ var yy3=pts[i][1]/H; if(yy3<ymin)ymin=yy3; }
  }
  pts.n=n;pts.x0=x0*W;pts.x1=x1*W;pts.base=base*H;pts.ymin=ymin*H;
  return pts;
}
function scTop(p,px){
  var i=Math.round((px-p.x0)/(p.x1-p.x0)*p.n);
  if(i<0)i=0;if(i>p.n)i=p.n;return p[i][1];
}

/* ---------- 山体 ---------- */
function scMount(x,o){
  var p=o.ridge||scRidge(o),n=p.n,base=p.base,ymin=p.ymin,cols=o.cols,A=(o.a===undefined?1:o.a);
  var sd=o.seed||1,r=mkRng(sd*997+13),hgt=base-ymin;
  x.save();
  x.beginPath();x.moveTo(p[0][0],base);
  for(var i=0;i<=n;i++)x.lineTo(p[i][0],p[i][1]);
  x.lineTo(p[n][0],base);x.closePath();
  var g=x.createLinearGradient(0,ymin,0,base);
  if(o.grev){
    /* 顶部受云雾罩染偏亮，中段山骨最深，山脚再化开 */
    g.addColorStop(0,scR(o.gtop||'#246877',A*.98));g.addColorStop(.10,scR(o.gtop||'#246877',A*.98));
    g.addColorStop(.26,scR(o.gcore||'#1d4940',A*.99));g.addColorStop(.46,scR(o.gcore||'#255648',A*.96));
    g.addColorStop(.62,scR(cols[2],A*.92));g.addColorStop(.76,scR(cols[3],A*.74));
    g.addColorStop(.88,scR(cols[4],A*.50));g.addColorStop(.96,scR(cols[4],A*.20));
    g.addColorStop(1,scR(cols[4],0.02));
  }else{
    g.addColorStop(0,scR(cols[0],A));g.addColorStop(.20,scR(cols[0],A*.97));
    g.addColorStop(.38,scR(cols[1],A*.95));g.addColorStop(.58,scR(cols[2],A*.92));
    g.addColorStop(.72,scR(cols[3],A*.86));g.addColorStop(.86,scR(cols[4],A*.40));
    g.addColorStop(.95,scR(cols[4],A*.12));g.addColorStop(1,scR(cols[4],0));
  }
  x.fillStyle=g;x.fill();
  x.save();x.clip();
  if(o.crest){
    x.beginPath();x.moveTo(p[0][0],p[0][1]);
    for(i=1;i<=n;i++)x.lineTo(p[i][0],p[i][1]);
    x.lineJoin='round';
    x.strokeStyle=scR(o.crestc||cols[1],(o.crest)*.75*A);x.lineWidth=Math.max(5,hgt*.075);x.stroke();
    x.lineWidth=Math.max(3,hgt*.026);x.strokeStyle=scR('#3a5238',(o.crest)*.45*A);x.stroke();
  }
  var mt=(hgt>110?scMottle():null);
  if(mt){x.save();x.globalCompositeOperation='overlay';x.globalAlpha=.55;
    x.translate((sd*37)%512,(sd*211)%512);
    x.fillStyle=x.createPattern(mt,'repeat');x.fill();x.restore();}

  /* 局部峰 */
  var hs=[];
  for(i=3;i<n-3;i++){
    var lo=true;
    for(var j=-3;j<=3;j++)if(p[i+j][1]<p[i][1]-.5){lo=false;break}
    if(lo)hs.push(i);
  }
  /* 主要峰（用于明暗面） */
  var hs2=[],lastpx=-1e9;
  for(i=20;i<n-20;i++){
    if(p[i][1]>base-hgt*.30)continue;
    var okp=true;
    for(j=-20;j<=20;j+=2)if(p[i+j][1]<p[i][1]-.5){okp=false;break}
    if(!okp)continue;
    if(p[i][0]-lastpx<W*.055)continue;
    lastpx=p[i][0];hs2.push(i);
  }
  var hi=o.hi||'#b9caa6',dk=o.dk||'#25453d';
  for(q=0;q<hs2.length;q++){
    var idx=hs2[q],px=p[idx][0],py=p[idx][1],hh=base-py;
    var rr=Math.min(hh*.30,hgt*.26);
    scBlob(x,dk,px-rr*.42,py+hh*.30,rr,rr*.80,.52*A);
    scBlob(x,hi,px+rr*.45,py+hh*.05,rr*.86,rr*.42,.44*A);
  }
  /* 受光岩面：赭黄/淡青提亮块，制造山体内部明暗起伏 */
  var NLT=(o.lit===undefined?Math.round(hgt/(H*.024)):o.lit);
  for(q=0;q<NLT;q++){
    var lx=p[0][0]+r()*(p[n][0]-p[0][0]);
    var ltop=scTop(p,lx),lfr=(.04+.62*Math.pow(r(),1.25));
    var ly=ltop+(base-ltop)*lfr;
    var lwv=hgt*(.09+r()*.20);
    scBlob(x,r()<.52?'#e3c68d':(r()<.6?'#adc5a4':'#efdcb0'),lx,ly,lwv,lwv*(.34+r()*.5),(.16+r()*.24)*A);
  }
  /* 岩面分界：由峰顶向下放射的折线；一侧压暗、一侧提亮，形成体块 */
  var NRB=(o.rib===undefined?3:o.rib);
  for(q=0;q<NRB;q++){
    var ridx=(hs2.length?hs2[q%hs2.length]:(3+((r()*(n-6))|0)));
    var rpx=p[ridx][0],rpy=p[ridx][1],rh0=base-rpy;
    if(rh0<hgt*.22)continue;
    var dir=(r()<.5?-1:1),nseg=3+((r()*2)|0),pts=[],s2;
    for(s2=0;s2<=nseg;s2++){
      var tt=s2/nseg;
      pts.push([rpx+dir*rh0*(tt*(.12+r()*.12))+(fbm(tt*3.1+q*7.3,sd+q,2)-.5)*rh0*.10,
                rpy+tt*rh0*(.78+r()*.18)]);
    }
    var wA=rh0*(.085+r()*.075);
    /* 暗面 */
    x.beginPath();x.moveTo(pts[0][0],pts[0][1]);
    for(s2=1;s2<pts.length;s2++)x.lineTo(pts[s2][0],pts[s2][1]);
    for(s2=pts.length-1;s2>=0;s2--)x.lineTo(pts[s2][0]-dir*wA*(.55+.30*(s2%2)),pts[s2][1]);
    x.closePath();x.fillStyle=scR('#1c3a33',(.14+r()*.12)*A);x.fill();
    /* 亮面（赭黄/淡青岩壁） */
    x.beginPath();x.moveTo(pts[0][0],pts[0][1]);
    for(s2=1;s2<pts.length;s2++)x.lineTo(pts[s2][0],pts[s2][1]);
    for(s2=pts.length-1;s2>=0;s2--)x.lineTo(pts[s2][0]+dir*wA*(.50+.28*(s2%2)),pts[s2][1]);
    x.closePath();x.fillStyle=scR(r()<.45?'#c8a266':'#9dba9b',(.09+r()*.12)*A);x.fill();
    /* 分界线 */
    x.beginPath();x.moveTo(pts[0][0],pts[0][1]);
    for(s2=1;s2<pts.length;s2++)x.lineTo(pts[s2][0]+(r()-.5)*14,pts[s2][1]);
    x.strokeStyle=scR('#16302a',(.18+r()*.18)*A);x.lineWidth=1.2+r()*1.4;x.lineCap='round';x.stroke();
  }
  /* 山石轮廓小笔（折线rock marks） */
  var NRK=(o.rock===undefined?18:o.rock);
  for(q=0;q<NRK;q++){
    var rx2=p.x0+r()*(p.x1-p.x0),rt=scTop(p,rx2),dep=Math.pow(r(),1.25)*.78;
    if(dep>.72)continue;
    var rd2=dep*(base-rt),ry2=rt+rd2,fadeR=1-dep*1.25;
    var rw=Math.max(8,hgt*(.030+r()*.072)),rhh=rw*(.30+r()*.55);
    x.beginPath();x.moveTo(rx2-rw,ry2);x.lineTo(rx2-rw*.15,ry2-rhh);
    x.lineTo(rx2+rw*.5,ry2-rhh*.4);x.lineTo(rx2+rw,ry2);
    x.strokeStyle=scR(r()<.8?'#1b2d27':cols[0],(.28+r()*.36)*fadeR);
    x.lineWidth=1.0+r()*1.6;x.stroke();
  }
  /* 密集小岩块：每个岩块一个亮面 + 上缘墨弧（原图山体的"碎石坡"质感） */
  var NLB=(o.lump===undefined?Math.round(hgt/(H*.0085)):o.lump);
  for(q=0;q<NLB;q++){
    var lpx=p.x0+r()*(p.x1-p.x0),lty=scTop(p,lpx),ldp=Math.pow(r(),1.08)*.74;
    var lpy=lty+(base-lty)*ldp;
    var lrad=Math.max(6,hgt*(.014+r()*.036));
    var fadeL=Math.max(.22,1-ldp*.85);
    scBlobRot(x,r()<.46?'#c9a163':(r()<.55?'#7fae9b':'#3d6f66'),lpx,lpy,lrad*1.20,lrad*.86,(.15+r()*.20)*fadeL,(r()-.5)*1.0);
    x.save();x.translate(lpx,lpy);x.scale(1,.66);
    x.beginPath();x.arc(0,0,lrad,Math.PI*1.02,Math.PI*1.98);
    x.restore();
    x.strokeStyle=scR('#16332c',(.30+r()*.42)*fadeL);x.lineWidth=1.0+r()*1.5;x.stroke();
  }
  /* 大块淡彩斑驳 */
  var nw=(o.wash===undefined?10:o.wash);
  for(q=0;q<nw;q++){
    var wpx=p.x0+r()*(p.x1-p.x0),ty=scTop(p,wpx),dd=Math.pow(r(),1.3);
    var wy=ty+(base-ty)*dd*.8;
    var wr=Math.max(28,hgt*(.24+r()*.55));
    var dark=r()<.55;
    scBlobRot(x,dark?cols[0]:'#f6e8c2',wpx,wy,wr,wr*(.25+r()*.4),dark?.16+r()*.16:.12+r()*.12,(r()-.5)*.5);
  }
  /* 岩层线 */
  var K=o.strata||0;
  for(var k=1;k<=K;k++){
    var dk=.15*k+.06;
    x.beginPath();var pen=false;
    for(i=0;i<=n;i+=2){
      if(r()<.34)pen=false;
      var yy2=p[i][1]+(base-p[i][1])*dk;
      var wob=(fbm(i*.08+k*13.1,sd+k*7,3)-.5)*(base-p[i][1])*.12;
      if(!pen){x.moveTo(p[i][0],yy2+wob);pen=true}else x.lineTo(p[i][0],yy2+wob);
    }
    x.strokeStyle=scR(cols[0],.10+.10*r());x.lineWidth=1.4+2.0*r();x.stroke();
  }
  /* 干笔皴染：高反差墨/粉斑（石面明暗交错） */
  var NBL=(o.blot===undefined?Math.round(hgt/(H*.010)):o.blot);
  for(q=0;q<NBL;q++){
    var bpx=p.x0+r()*(p.x1-p.x0),bty=scTop(p,bpx),bdp=Math.pow(r(),1.05)*.90;
    var bpy=bty+(base-bty)*bdp,bwr=Math.max(7,hgt*(.016+r()*.038));
    var bdk=r()<.58,bFade=Math.max(.12,1-bdp*.92);
    scBlobRot(x,bdk?'#16362e':'#f4e3ba',bpx,bpy,bwr,bwr*(.42+r()*.75),(bdk?.32+r()*.30:.22+r()*.22)*bFade,(r()-.5)*1.1);
  }
  /* 折面块体（岩面明暗） */
  var NF=(o.facet===undefined?0:o.facet);
  for(q=0;q<NF;q++){
    var fx=p.x0+r()*(p.x1-p.x0),ft=scTop(p,fx),fdep=Math.pow(r(),1.15)*.80;
    var fy=ft+(base-ft)*fdep,fadeF=Math.max(.08,1-fdep*1.05);
    var fw=Math.max(26,hgt*(.075+r()*.145)),fh=fw*(.70+r()*1.05),fsg=r()<.5?1:-1;
    x.beginPath();x.moveTo(fx,fy);
    x.lineTo(fx+fw*.52*fsg,fy-fh*.22);
    x.lineTo(fx+fw*.88*fsg,fy+fh*.80);
    x.lineTo(fx+fw*.26*fsg,fy+fh);
    x.closePath();
    x.fillStyle=scR(r()<.52?'#12322c':(r()<.6?'#c9a163':'#6f9f8c'),(.17+r()*.22)*fadeF);x.fill();
    x.strokeStyle=scR('#12241f',(.08+r()*.10)*fadeF);x.lineWidth=1.1+r()*1.2;x.stroke();
  }
  /* 皴笔：成组短笔（3~7 笔一簇），随山势 45~75°，笔长 = 山高 3~8%，带飞白断续 */
  var NS=(o.stroke===0?0:(o.stroke===undefined?30:o.stroke));
  for(q=0;q<NS;q++){
   var ccx=p.x0+r()*(p.x1-p.x0),ccy0=scTop(p,ccx),ccd=.14+Math.pow(r(),1.15)*.38;
   var ccy=ccy0+(base-ccy0)*ccd,cnum=3+((r()*5)|0);
   var baseAng=1.10+(r()-.5)*.46;
   for(var cu=0;cu<cnum;cu++){
    var spx=Math.max(p.x0,Math.min(p.x1,ccx+(r()-.5)*hgt*.30));
    var sty=scTop(p,spx);
    var spy=Math.min(base-4,ccy+(r()-.5)*hgt*.10);
    if(spy<sty+4)spy=sty+4+r()*10;
    var L=hgt*(.030+r()*.050);
    var ang=baseAng+(r()-.5)*.30;
    var slw=.9+r()*2.6;
    var fadeS=Math.max(.30,1-((spy-sty)/Math.max(1,base-sty))*.55);
    var scol=scR(r()<.52?'#12302a':(r()<.5?cols[1]:cols[3]),(.32+r()*.44)*fadeS);
    var ox2=0,oy2=0,rem=L;
    while(rem>2){
      var seg=Math.min(rem,rem*(.22+r()*.45));
      x.beginPath();x.moveTo(spx+ox2,spy+oy2);
      x.quadraticCurveTo(spx+ox2+Math.cos(ang)*seg*.5+(r()-.5)*seg*.16,spy+oy2+Math.sin(ang)*seg*.5+(r()-.5)*seg*.16,
                         spx+ox2+Math.cos(ang)*seg,spy+oy2+Math.sin(ang)*seg);
      x.strokeStyle=scol;x.lineWidth=slw;x.lineCap='round';x.stroke();
      ox2+=Math.cos(ang)*(seg+seg*(.25+r()*.55));oy2+=Math.sin(ang)*(seg+seg*(.25+r()*.55));
      rem-=seg+seg*.35;
      if(r()<.35)break;
    }
   }
  }
  /* 苔点 */
  var ND=(o.dot===0?0:(o.dot===undefined?18:o.dot));
  for(q=0;q<ND;q++){
    var di=2+((r()*(n-4))|0),k2=3+((r()*6)|0);
    var dbx=p[di][0]+(r()-.5)*40,dby=p[di][1]+r()*34;
    for(var m=0;m<k2;m++)
      scEll(x,dbx+(r()-.5)*34,dby+(r()-.5)*22,3+r()*6,2.4+r()*4.4,scR('#15251e',.32+r()*.34));
    if(r()<.4)scEll(x,dbx+(r()-.5)*60,dby+18+r()*22,4+r()*7,3+r()*4,scR('#17271f',.26+r()*.24));
  }
  x.restore();/* clip end */

  /* 山脊墨线 */
  x.lineCap='round';x.lineJoin='round';
  var inkC=o.inkc||'#24362f';
  for(i=0;i<n;i+=4){
    var i2=Math.min(n,i+4),aa=.42+.50*fbm(i*.06+sd*5.7,sd+2,3);
    if(p[i][1]>base-hgt*.075)continue;
    if(vnoise(i*.31+sd*2.3,sd+8)<.22)continue;
    x.beginPath();x.moveTo(p[i][0],p[i][1]);
    for(j=i+1;j<=i2;j++)x.lineTo(p[j][0],p[j][1]);
    x.strokeStyle=scR(inkC,Math.min(.90,aa*.88)*(o.ink===undefined?1:o.ink));x.lineWidth=(1.2+1.7*vnoise(i*.11+sd,sd+4))*(o.lw||1);x.stroke();
  }
  /* 树 */
  var tr=o.tree||0;
  if(tr>0){
    var th=(o.treeH||70),lastx=-1e9;
    for(i=10;i<n-10;i++){
      if(p[i][1]>ymin+hgt*.42)continue;
      var pk2=true;
      for(j=-10;j<=10;j+=2)if(p[i+j][1]<p[i][1]-.5){pk2=false;break}
      if(pk2){if(r()>tr*1.2)continue}
      else if(r()>tr*.10)continue;
      if(p[i][0]-lastx<54)continue;
      lastx=p[i][0];
      var kk=pk2?1+((r()*3)|0):1;
      for(j=0;j<kk;j++)
        scPineRec(p[i][0]+(r()-.5)*56,p[i][1]+14,th*(.26+r()*.58)*(o.tscale||1));
    }
    var nt=o.slope||0;
    for(q=0;q<nt;q++){
      var sx2=p.x0+r()*(p.x1-p.x0),ty2=scTop(p,sx2),dy=Math.pow(r(),1.4)*(base-ty2)*.55;
      scPineRec(sx2,ty2+dy,th*.42*(.5+r()*.5)*(o.tscale||1));
    }
  }
  x.restore();
}

/* ---------- 松树 ---------- */
var SC_CANOPY =[];
function scCanopy(k){
  if(SC_CANOPY[k])return SC_CANOPY[k];
  var c=scNewC(96,48);if(!c)return null;
  var g=c.getContext('2d'),r=mkRng(311+k*97);
  for(var i=0;i<30;i++){
    var cx=10+r()*76,cy=24+(r()-.5)*24,rx=5+r()*12,ry=2.6+r()*5.4;
    g.fillStyle='rgba(13,27,21,'+(.46+r()*.38).toFixed(3)+')';
    g.beginPath();g.save();g.translate(cx,cy);g.scale(1,ry/rx);g.arc(0,0,rx,0,6.2832);g.restore();g.fill();
  }
  SC_CANOPY[k]=c;return c;
}
function scPine(x,tx,ty,h,rd){
  var lean=(rd()-.5)*1.1;
  var tw=Math.max(1.3,h*.055);
  /* 主干（微弯、上细） */
  x.lineCap='round';
  for(var seg=0;seg<3;seg++){
    var u0=seg/3,u1=(seg+1)/3;
    x.strokeStyle='rgba(38,31,20,'+(0.88-seg*.08)+')';
    x.lineWidth=tw*(1-seg*.22);
    x.beginPath();
    x.moveTo(tx+lean*h*.16*u0*u0,ty-h*.80*u0);
    x.quadraticCurveTo(tx+lean*h*.16*((u0+u1)/2)*((u0+u1)/2)+lean*h*.05,ty-h*.80*(u0+u1)/2,
                       tx+lean*h*.16*u1*u1,ty-h*.80*u1);
    x.stroke();
  }
  /* 横枝 + 松针团 */
  var L=3+((rd()*3)|0);
  for(var i=0;i<L;i++){
    var u=.22+.58*(i/Math.max(1,L-1)), yy=ty-h*.80*u;
    var dir=(i%2?1:-1)*(.65+rd()*.8);
    var bl=h*(.40-.20*u)*(.65+rd()*.55);
    var bx=tx+lean*h*.16*u*u, ex=bx+dir*bl, ey=yy-bl*.26;
    x.strokeStyle='rgba(40,33,22,0.8)';x.lineWidth=Math.max(.9,h*.030);
    x.beginPath();x.moveTo(bx,yy);x.quadraticCurveTo(bx+dir*bl*.55,yy-bl*.07,ex,ey);x.stroke();
    var sp=scCanopy((rd()*4)|0);
    if(sp){x.globalAlpha=.86;x.drawImage(sp,ex-bl*.86,ey-bl*.56,bl*1.72,bl*1.12);x.globalAlpha=1;}
    /* 松针放射短笔 */
    for(var j=0;j<13;j++){
      var a2=-Math.PI*.5+(rd()-.5)*2.3, l2=h*(.05+rd()*.07);
      x.strokeStyle='rgba(22,36,26,'+(.30+rd()*.34)+')';x.lineWidth=Math.max(.7,h*.012);
      x.beginPath();x.moveTo(ex+(rd()-.5)*bl*.65,ey+(rd()-.35)*bl*.22);
      x.lineTo(ex+Math.cos(a2)*l2,ey+Math.sin(a2)*l2);x.stroke();
    }
  }
  /* 顶簇 */
  var tp=scCanopy((rd()*4)|0);
  if(tp){x.globalAlpha=.9;x.drawImage(tp,tx+lean*h*.16-h*.22,ty-h*.80-h*.22,h*.44,h*.30);x.globalAlpha=1;}
  for(var k2=0;k2<16;k2++){
    var a3=-Math.PI*.5+(rd()-.5)*2.6,l3=h*(.06+rd()*.08);
    x.strokeStyle='rgba(22,36,26,'+(.32+rd()*.34)+')';x.lineWidth=Math.max(.7,h*.012);
    x.beginPath();x.moveTo(tx+lean*h*.16+(rd()-.5)*h*.14,ty-h*.80+(rd()-.5)*h*.05);
    x.lineTo(tx+lean*h*.16+Math.cos(a3)*l3,ty-h*.80+Math.sin(a3)*l3);x.stroke();
  }
}
/* ---------- 天空 ---------- */
function scSky(x){
  var g=x.createLinearGradient(0,0,0,H*.55);
  g.addColorStop(0,'#f4d199');g.addColorStop(.35,'#f5d29a');
  g.addColorStop(.68,'#f7d5a1');g.addColorStop(1,'#f9d8a6');
  x.fillStyle=g;x.fillRect(0,0,W,H);
  var sx=SUN.xp/100*W,sy=SUN.yp/100*H;
  scBlob(x,'#ffdc98',sx,sy,W*.13,H*.16,.28);
  scBlob(x,'#ffeec4',sx,sy,W*.045,H*.062,.38);
  var r=mkRng(4711),i;
  for(i=0;i<140;i++){
    var cx=r()*W,cy=H*(.01+r()*.34),rx=W*(.03+r()*.13),ry=H*(.008+r()*.026);
    var lt=r()<.55;
    scBlob(x,lt?'#fbecd0':'#cb9f68',cx,cy,rx,ry,lt?.10+r()*.10:.05+r()*.07);
  }
  for(i=0;i<30;i++){
    var cx2=r()*W,cy2=H*(.03+r()*.16),rx2=W*(.10+r()*.20),ry2=H*(.006+r()*.016);
    scBlob(x,'#fdefcd',cx2,cy2,rx2,ry2,.09+r()*.11);
  }
  for(i=0;i<80;i++){ scCurl(x,W*(.05+r()*.95),H*(.02+r()*.32),W*(.003+r()*.009),r()<.5?1:-1,r(),.07); }
  for(i=0;i<120;i++){ scCurl(x,W*(.70+r()*.30),H*(.04+r()*.30),W*(.004+r()*.013),r()<.5?1:-1,r(),.09); }
  for(i=0;i<22;i++){ scBlob(x,'#e8c483',W*(.74+r()*.24),H*(.06+r()*.28),W*(.02+r()*.05),H*(.010+r()*.026),.07+r()*.08); }
  scRibbon(x,W*.70,H*.62,W*.99,H*.42,H*.035,W*.0075,.28,3);
  scRibbon(x,W*.74,H*.70,W*.97,H*.55,H*.030,W*.0060,.24,7);
  scRibbon(x,W*.20,H*.47,W*.46,H*.38,H*.020,W*.0050,.16,9);
}
function scRibbon(x,x0,y0,x1,y1,amp,w,al,seed){
  var r=mkRng(seed),n=6,i,pts=[];
  for(i=0;i<=n;i++)pts.push([x0+(x1-x0)*i/n,y0+(y1-y0)*i/n+Math.sin(i*1.7+seed)*amp*(.45+r()*.55)]);
  x.save();x.lineCap='round';x.lineJoin='round';
  for(var pass=0;pass<2;pass++){
    x.beginPath();x.moveTo(pts[0][0],pts[0][1]);
    for(i=1;i<n;i++)x.quadraticCurveTo(pts[i][0],pts[i][1],(pts[i][0]+pts[i+1][0])*.5,(pts[i][1]+pts[i+1][1])*.5);
    x.lineTo(pts[n][0],pts[n][1]);
    x.strokeStyle=pass?'rgba(254,246,220,'+al.toFixed(3)+')':'rgba(198,150,72,'+(al*.75).toFixed(3)+')';
    x.lineWidth=pass?w*.5:w;x.stroke();
  }
  x.restore();
}
function scCurl(x,cx,cy,R,dir,ph,al){
  x.save();x.translate(cx,cy);x.scale(1,.62);
  x.beginPath();
  var turns=1.25,t,n=22;
  for(var i=0;i<=n;i++){
    t=i/n;var a=ph*6.283+t*turns*6.283*dir;
    var rad=R*(.15+.85*t);
    if(i===0)x.moveTo(Math.cos(a)*rad,Math.sin(a)*rad);
    else x.lineTo(Math.cos(a)*rad,Math.sin(a)*rad);
  }
  x.strokeStyle='rgba(196,148,72,'+(al||.20)+')';x.lineWidth=Math.max(1.2,R*.10);x.lineCap='round';x.stroke();
  x.restore();
}
function scSunDisc(x){
  var cx=SUN.xp/100*W,cy=SUN.yp/100*H,r=SUN.r;
  x.save();
  var g=x.createLinearGradient(0,cy-r,0,cy+r*.9);
  g.addColorStop(0,'rgba(174,46,10,0.95)');g.addColorStop(.30,'rgba(210,84,22,0.96)');
  g.addColorStop(.62,'rgba(238,148,54,0.96)');g.addColorStop(1,'rgba(252,212,132,0.90)');
  x.fillStyle=g;x.beginPath();x.arc(cx,cy,r,0,TAU);x.fill();
  x.globalAlpha=.35;x.strokeStyle='rgba(226,140,60,1)';x.lineWidth=16;x.stroke();
  x.restore();
  x.save();x.globalCompositeOperation='screen';
  scBlob(x,'#ffb349',cx,cy,r*3.2,r*2.4,.20);
  x.restore();
}

/* ---------- 水面 ---------- */
function scWater(x){
  var y0=.40*H;
  var g=x.createLinearGradient(0,y0,0,H);
  g.addColorStop(0,'rgba(236,214,170,0)');g.addColorStop(.07,'rgba(232,206,162,.84)');
  g.addColorStop(.30,'rgba(222,192,144,.94)');g.addColorStop(.60,'rgba(228,199,151,.97)');
  g.addColorStop(1,'rgba(238,212,166,1)');
  x.fillStyle=g;x.fillRect(0,y0,W,H-y0);
}
function scRipple(x,seed,count){
  var r=mkRng(seed);
  for(var i=0;i<count;i++){
    var yy=H*(.42+Math.pow(r(),1.12)*.58),xx=r()*W,ll=r()*r(),len=30+ll*820;
    var lt=r()<.66,al=lt?(.05+r()*.20):(.04+r()*.10);
    x.strokeStyle=lt?'rgba(255,251,232,'+al.toFixed(3)+')':'rgba(104,94,64,'+al.toFixed(3)+')';
    x.lineWidth=.8+r()*1.5;x.lineCap='round';
    x.beginPath();x.moveTo(xx,yy);
    x.quadraticCurveTo(xx+len*.5,yy+(r()-.5)*6,xx+len,yy+(r()-.5)*5);x.stroke();
  }
}
/* 倒影（把山脊关于水面线镜像） */
function scReflect(x,p,col,a,seed){
  var r=mkRng(seed),base=p.base;
  for(var i=0;i<640;i++){
    var px=p.x0+r()*(p.x1-p.x0),h=(base-scTop(p,px));
    var d=r();
    scBlobRot(x,col,px,base+h*d*.52,h*(.055+r()*.13),h*(.010+r()*.018),
              a*(.55-r()*.36)*(1-d*.55),(r()-.5)*.05);
  }
  for(i=0;i<260;i++){
    var px2=p.x0+r()*(p.x1-p.x0),hh2=(base-scTop(p,px2)),d2=r();
    scBlobRot(x,'#f6ead0',px2,base+hh2*d2*.55,hh2*(.040+r()*.10),hh2*(.006+r()*.010),
              a*.42*(.55-r()*.34)*(1-d2*.5),(r()-.5)*.04);
  }
}

/* ---------- 云雾 ---------- */
function scMist(x,cy,h,a,seed,n,warm,xr){
  cy*=H;h*=H;
  var r=mkRng(seed),xa=xr?xr[0]*W:0,xb=xr?xr[1]*W:W;
  for(var c=0;c<n;c++){
    var ccx=xa+r()*(xb-xa),ccy=cy+(r()-.5)*h*1.2;
    var cw=W*(.026+r()*.050),ch=h*(.42+r()*.82);
    var np=5+((r()*7)|0),i;
    for(i=0;i<np;i++){
      var tt=(i/Math.max(1,np-1))-.5;
      var px2=ccx+tt*cw*2.1+(r()-.5)*cw*.6,py2=ccy+(r()-.5)*ch*.9;
      var rr=cw*(.32+r()*.62);
      scBlob(x,'#fae6c2',px2,py2,rr,rr*(.26+r()*.34),a*(.34+r()*.58));
      if(r()<.36)scBlob(x,'#fff4da',px2+(r()-.5)*rr,py2-rr*.16,rr*.52,rr*(.15+r()*.17),a*(.30+r()*.34));
    }
  }
  if(warm){
    for(i=0;i<Math.round(n*.4);i++){
      var cx2=xa+r()*(xb-xa),ww2=W*(.04+r()*.09),hh2=h*(.3+r()*.5);
      scBlob(x,warm,cx2,cy+h*(.3+r()*.5),ww2,hh2,a*.32);
    }
  }
}

/* ---------- 细节：瀑布 ---------- */
function scFall(x,cx,ytop,ybot,wd,seed){
  var r=mkRng(seed),h=ybot-ytop,i;
  x.save();
  var g=x.createLinearGradient(0,ytop,0,ybot);
  g.addColorStop(0,'rgba(252,249,236,0)');g.addColorStop(.08,'rgba(252,249,236,0.46)');
  g.addColorStop(.7,'rgba(253,251,240,0.40)');g.addColorStop(1,'rgba(253,251,238,0)');
  x.beginPath();
  x.moveTo(cx-wd*.42,ytop);x.lineTo(cx+wd*.42,ytop);
  x.lineTo(cx+wd*.72,ybot);x.lineTo(cx-wd*.72,ybot);x.closePath();
  x.fillStyle=g;x.fill();
  for(i=0;i<14;i++){
    var u=((i+.5)/14-.5)*2;
    var xx=cx+u*wd*.55,ww=wd*(.030+r()*.055);
    x.strokeStyle='rgba(255,255,250,'+(.26+r()*.44).toFixed(3)+')';x.lineWidth=ww;
    x.beginPath();x.moveTo(xx,ytop+h*.04);
    x.quadraticCurveTo(xx+u*wd*.32,ytop+h*.5,xx+u*wd*.55,ybot);x.stroke();
  }
  scBlob(x,'#fffbea',cx,ybot,wd*1.6,wd*.65,.40);
  scBlob(x,'#fff8e2',cx,ybot+h*.02,wd*2.4,wd*.85,.22);
  x.restore();
}

/* ---------- 细节：梅枝 ---------- */
function scPlum(x,bx,by,sc,seed,dir){
  var r=mkRng(seed),stack=[],i,j;
  var blossom=[];
  stack.push([bx,by,-1.5708+ (dir||0),sc,0]);
  x.lineCap='round';
  while(stack.length){
    var s=stack.pop();
    var px=s[0],py=s[1],ang=s[2],len=s[3],dep=s[4];
    var wd=Math.max(1.2,sc*.055*(1-dep*.28));
    x.strokeStyle='rgba(58,40,26,'+(.72-.1*dep)+')';x.lineWidth=wd;
    x.beginPath();x.moveTo(px,py);
    var mx=px+Math.cos(ang)*len*.5+(r()-.5)*len*.3,my=py+Math.sin(ang)*len*.5;
    var ex=px+Math.cos(ang)*len,ey=py+Math.sin(ang)*len;
    x.quadraticCurveTo(mx,my,ex,ey);x.stroke();
    if(dep>=3){blossom.push([ex,ey]);blossom.push([mx,my]);}
    if(dep<4){
      var nb=dep===0?3:2;
      for(j=0;j<nb;j++){
        var na=ang+(r()-.5)*1.3+(j-(nb-1)/2)*.5;
        stack.push([ex,ey,na,len*(.62+r()*.22),dep+1]);
      }
    }
  }
  /* 花：朱砂点 */
  for(i=0;i<blossom.length;i++){
    var b=blossom[i],k=4+((r()*4)|0);
    scBlob(x,'#d8522f',b[0],b[1],sc*.16,sc*.14,.14);
    for(j=0;j<k;j++){
      var ox=b[0]+(r()-.5)*sc*.34,oy=b[1]+(r()-.5)*sc*.30;
      scEll(x,ox,oy,sc*(.020+r()*.022),sc*(.017+r()*.020),'rgba(188,46,26,'+(.5+r()*.4)+')');
    }
  }
}
/* 红叶树丛（点叶） */
function scRedTree(x,cx,cy,h,seed){
  var r=mkRng(seed),i,j,tips=[],stack=[[cx,cy,-1.5708,h*.52,0]];
  x.lineCap='round';
  while(stack.length){
    var s=stack.pop(),px=s[0],py=s[1],ang=s[2],len=s[3],dep=s[4];
    var ex=px+Math.cos(ang)*len,ey=py+Math.sin(ang)*len;
    x.strokeStyle='rgba(52,36,22,'+(.72-.12*dep)+')';
    x.lineWidth=Math.max(1.4,h*.055*(1-dep*.28));
    x.beginPath();x.moveTo(px,py);
    x.quadraticCurveTo(px+Math.cos(ang)*len*.5+(r()-.5)*len*.3,py+Math.sin(ang)*len*.5,ex,ey);x.stroke();
    if(dep>=2)tips.push([ex,ey]);
    if(dep<3)for(j=0;j<2;j++)stack.push([ex,ey,ang+(r()-.5)*.9+(j?-.5:.5),len*(.58+r()*.22),dep+1]);
  }
  for(i=0;i<tips.length;i++){
    var tp=tips[i],n=9+((r()*8)|0);
    scBlob(x,'#dd4a22',tp[0],tp[1],h*.24,h*.19,.17);
    for(j=0;j<n;j++){
      var ox=(r()-.5)*h*.44,oy=(r()-.5)*h*.34;
      scEll(x,tp[0]+ox,tp[1]+oy,h*(.020+r()*.026),h*(.015+r()*.020),'rgba(214,58,28,'+(.35+r()*.45)+')');
    }
  }
}

/* ---------- 细节：亭 ---------- */
function scPavilion(x,cx,by,s){
  /* s = 亭尺寸单位（世界像素），总高≈1.66s */
  x.save();x.translate(cx,by);
  /* 台基 */
  x.fillStyle='rgba(126,102,68,0.78)';x.fillRect(-s*1.05,-s*.12,s*2.10,s*.12);
  /* 内墙 */
  x.fillStyle='rgba(236,214,172,0.70)';x.fillRect(-s*.64,-s*.86,s*1.28,s*.76);
  /* 柱 */
  x.fillStyle='rgba(122,58,42,0.92)';
  for(var i=-1;i<=1;i++)x.fillRect(i*s*.60-s*.045,-s*.88,s*.09,s*.78);
  /* 栏杆 */
  x.strokeStyle='rgba(96,72,46,0.50)';x.lineWidth=Math.max(1,s*.045);
  x.beginPath();x.moveTo(-s*.64,-s*.30);x.lineTo(s*.64,-s*.30);x.stroke();
  function roof(y0,w,h){
    x.beginPath();
    x.moveTo(-w,-y0);
    x.quadraticCurveTo(-w*.45,-y0-h*.16,-w*.20,-y0-h);
    x.lineTo(w*.20,-y0-h);
    x.quadraticCurveTo(w*.45,-y0-h*.16,w,-y0);
    x.quadraticCurveTo(0,-y0+h*.20,-w,-y0);
    x.closePath();
    x.fillStyle='rgba(92,62,42,0.94)';x.fill();
    x.strokeStyle='rgba(44,30,20,0.55)';x.lineWidth=Math.max(1,s*.030);x.stroke();
  }
  roof(s*.90,s*.78,s*.50);
  roof(1.38*s,s*.42,s*.34);
  x.restore();
}

/* ---------- 细节：拱桥 ---------- */
function scBridge(x,x0,x1,yb,s,seed){
  /* yb = 桥面拱顶 y, s = 桥身高度单位 */
  x.save();
  var mid=(x0+x1)/2,hw=(x1-x0)/2,r=mkRng(seed*31+5);
  var deck=function(t){return yb+s*.46*(1-t*t)};
  var botY=yb+s*1.05;
  /* 外轮廓 + 三个拱洞（evenodd 挖空） */
  var i,t,u;
  x.beginPath();
  x.moveTo(x0,botY);
  for(i=0;i<=48;i++){t=i/48;u=t*2-1;x.lineTo(x0+(x1-x0)*t,deck(u))}
  x.lineTo(x1,botY);x.closePath();
  var arch=function(cx,w,hh){
    x.moveTo(cx-w,botY);
    for(var q=0;q<=20;q++){var a=Math.PI*(1-q/20);x.lineTo(cx+Math.cos(a)*w,botY-Math.sin(a)*hh)}
    x.lineTo(cx+w,botY);x.closePath();
  };
  arch(mid,hw*.40,s*.80);
  arch(mid-hw*.66,hw*.14,s*.38);
  arch(mid+hw*.66,hw*.14,s*.38);
  var g=x.createLinearGradient(0,yb-s*.2,0,botY);
  g.addColorStop(0,'rgba(232,216,182,0.95)');g.addColorStop(.55,'rgba(196,174,134,0.94)');
  g.addColorStop(1,'rgba(150,128,94,0.92)');
  x.fillStyle=g;x.fill('evenodd');
  /* 墨线轮廓 */
  x.lineJoin='round';x.lineCap='round';
  x.strokeStyle='rgba(68,52,34,0.62)';x.lineWidth=Math.max(1.4,s*.055);
  x.beginPath();
  for(i=0;i<=48;i++){t=i/48;u=t*2-1;var yy=deck(u);if(i===0)x.moveTo(x0+(x1-x0)*t,yy);else x.lineTo(x0+(x1-x0)*t,yy)}
  x.stroke();
  x.lineWidth=Math.max(1,s*.045);
  x.beginPath();x.moveTo(x0,deck(-1));x.lineTo(x0,botY);x.moveTo(x1,deck(1));x.lineTo(x1,botY);x.stroke();
  var arches=[[mid,hw*.40,s*.80],[mid-hw*.66,hw*.14,s*.38],[mid+hw*.66,hw*.14,s*.38]];
  for(i=0;i<arches.length;i++){
    var A=arches[i];
    x.beginPath();
    for(var q2=0;q2<=20;q2++){var a2=Math.PI*(1-q2/20);var px=A[0]+Math.cos(a2)*A[1],py=botY-Math.sin(a2)*A[2];if(q2===0)x.moveTo(px,py);else x.lineTo(px,py)}
    x.strokeStyle='rgba(68,52,34,0.55)';x.lineWidth=Math.max(1.2,s*.045);x.stroke();
  }
  /* 栏杆点（望柱） */
  x.strokeStyle='rgba(74,56,36,0.55)';x.lineWidth=Math.max(1.2,s*.035);
  for(i=1;i<20;i++){
    t=i/20;u=t*2-1;var px2=x0+(x1-x0)*t,py2=deck(u);
    x.beginPath();x.moveTo(px2,py2);x.lineTo(px2,py2-s*(.30+r()*.05));x.stroke();
  }
  x.beginPath();
  for(i=0;i<=48;i++){t=i/48;u=t*2-1;var yy2=deck(u)-s*.30;if(i===0)x.moveTo(x0+(x1-x0)*t,yy2);else x.lineTo(x0+(x1-x0)*t,yy2)}
  x.strokeStyle='rgba(74,56,36,0.46)';x.lineWidth=Math.max(1.4,s*.045);x.stroke();
  x.restore();
}

/* ---------- 细节：渔舟 ---------- */
function scDeer(x,cx,by,s,seed){
  /* 三只白鹿：身/颈/头/腿，奶白 + 淡墨勾边 */
  var r=mkRng(seed||55);
  for(var i=0;i<3;i++){
    var dx=cx+(i-1)*s*1.15, hh=s*(i===1?1.0:(i===0?.86:.80));
    var col=i===1?'#f8f1de':'#f3ead4';
    var lw=Math.max(.8,hh*.045);
    /* 腿 */
    x.strokeStyle='rgba(96,80,58,.55)';x.lineWidth=lw;x.lineCap='round';
    for(var l=0;l<4;l++){
      var lx=dx+(l<2?-1:1)*hh*.30*(l%2?1:.78);
      x.beginPath();x.moveTo(lx,by-hh*.44);x.lineTo(lx+(l<2?-.05:.06)*hh,by);x.stroke();
    }
    /* 身 */
    x.save();x.translate(dx,by-hh*.50);x.scale(1,.52);
    x.beginPath();x.arc(0,0,hh*.46,0,TAU);x.fillStyle=col;x.fill();
    x.restore();
    /* 颈 + 头 */
    x.strokeStyle=col;x.lineWidth=hh*.17;x.lineCap='round';
    x.beginPath();x.moveTo(dx+hh*.26,by-hh*.56);x.quadraticCurveTo(dx+hh*.40,by-hh*.86,dx+hh*.46,by-hh*1.06);x.stroke();
    x.beginPath();x.arc(dx+hh*.50,by-hh*1.10,hh*.115,0,TAU);x.fillStyle=col;x.fill();
    /* 耳/角 */
    x.strokeStyle='rgba(120,100,70,.75)';x.lineWidth=lw*.8;
    x.beginPath();x.moveTo(dx+hh*.50,by-hh*1.16);x.lineTo(dx+hh*.44,by-hh*1.34);x.moveTo(dx+hh*.53,by-hh*1.16);x.lineTo(dx+hh*.58,by-hh*1.32);x.stroke();
    /* 淡墨勾边（腹线） */
    x.strokeStyle='rgba(104,88,62,.42)';x.lineWidth=lw;
    x.beginPath();x.moveTo(dx-hh*.40,by-hh*.40);x.quadraticCurveTo(dx,by-hh*.30,dx+hh*.40,by-hh*.42);x.stroke();
  }
}

function scBoat(x,cx,cy,s){
  x.save();x.translate(cx,cy);
  /* 倒影 */
  scBlob(x,'rgba(90,70,44,1)',0,s*.7,s*1.2,s*.35,.18);
  /* 船身 */
  x.beginPath();
  x.moveTo(-s,0);x.quadraticCurveTo(0,s*.26,s*.95,-s*.04);
  x.lineTo(s*.82,-s*.10);x.quadraticCurveTo(0,s*.10,-s*.86,-s*.10);
  x.closePath();
  x.fillStyle='rgba(64,48,32,0.92)';x.fill();
  /* 篷 */
  x.beginPath();x.moveTo(-s*.34,-s*.08);x.quadraticCurveTo(-s*.10,-s*.52,s*.18,-s*.08);x.closePath();
  x.fillStyle='rgba(120,96,60,0.9)';x.fill();
  /* 人 */
  x.fillStyle='rgba(60,48,36,0.9)';
  scEll(x,s*.42,-s*.20,s*.07,s*.13,'rgba(60,48,36,0.9)');
  x.beginPath();x.moveTo(s*.42-s*.16,-s*.30);x.lineTo(s*.42+s*.16,-s*.30);x.lineTo(s*.42,-s*.44);x.closePath();x.fill();
  /* 篙 */
  x.strokeStyle='rgba(70,54,36,0.8)';x.lineWidth=Math.max(1,s*.03);
  x.beginPath();x.moveTo(s*.5,-s*.42);x.lineTo(s*.86,s*.06);x.stroke();
  x.restore();
}

/* ---------- 细节：飞鹤 ---------- */
function scCrane(x,cx,cy,s,flip){
  x.save();x.translate(cx,cy);x.scale(flip?-1:1,1);x.lineCap='round';
  /* 双翼 */
  x.strokeStyle='rgba(255,252,240,0.92)';x.lineWidth=s*.15;
  x.beginPath();x.moveTo(-s*.05,-s*.02);x.quadraticCurveTo(-s*.34,-s*.26,-s*.52,-s*.12);x.stroke();
  x.beginPath();x.moveTo(s*.05,-s*.02);x.quadraticCurveTo(s*.18,-s*.44,s*.40,-s*.50);x.stroke();
  /* 黑翼尖 */
  x.strokeStyle='rgba(44,40,34,0.88)';x.lineWidth=s*.11;
  x.beginPath();x.moveTo(-s*.40,-s*.24);x.lineTo(-s*.56,-s*.10);x.stroke();
  x.beginPath();x.moveTo(s*.30,-s*.46);x.lineTo(s*.44,-s*.52);x.stroke();
  /* 身 */
  scEll(x,0,s*.02,s*.22,s*.10,'rgba(255,252,240,0.95)');
  /* 颈头 */
  x.strokeStyle='rgba(255,252,240,0.95)';x.lineWidth=s*.075;
  x.beginPath();x.moveTo(s*.16,0);x.quadraticCurveTo(s*.32,-s*.10,s*.44,-s*.04);x.stroke();
  scEll(x,s*.46,-s*.04,s*.045,s*.045,'rgba(190,60,40,0.9)');
  x.restore();
}

/* ---------- 杂项 ---------- */
function scNoiseTex(){
  if(SC_NOISE)return SC_NOISE;
  var c=scNewC(256,256);if(!c)return null;
  var g=c.getContext('2d'),id=g.createImageData(256,256),d=id.data,r=mkRng(9091);
  for(var i=0;i<d.length;i+=4){
    var v=128+(r()-.5)*110;
    d[i]=v;d[i+1]=v;d[i+2]=v;d[i+3]=255;
  }
  g.putImageData(id,0,0);
  SC_NOISE=c;return c;
}
var SC_MOTTLE=null;
function scMottle(){
  if(SC_MOTTLE)return SC_MOTTLE;
  var c=scNewC(512,512);if(!c)return null;
  var g=c.getContext('2d'),r=mkRng(4477);
  g.fillStyle='#808080';g.fillRect(0,0,512,512);
  for(var i=0;i<90;i++){
    var bx=r()*512,by=r()*512,rr=24+r()*150,light=r()<.5;
    var col=light?'255,255,255':'0,0,0',al=(.05+r()*.18).toFixed(3);
    for(var ox=-512;ox<=512;ox+=512)for(var oy=-512;oy<=512;oy+=512){
      var gr=g.createRadialGradient(bx+ox,by+oy,0,bx+ox,by+oy,rr);
      gr.addColorStop(0,'rgba('+col+','+al+')');gr.addColorStop(1,'rgba('+col+',0)');
      g.fillStyle=gr;g.beginPath();g.arc(bx+ox,by+oy,rr,0,6.2832);g.fill();
    }
  }
  SC_MOTTLE=c;return c;
}
var SC_INK=null;
function scInkTex(){
  if(SC_INK)return SC_INK;
  var c=scNewC(512,512);if(!c)return null;
  var g=c.getContext('2d'),r=mkRng(5521),i;
  g.lineCap='round';
  for(i=0;i<430;i++){
    var cx=r()*512,cy=r()*512;
    var ang=1.5708+(r()-.5)*1.5,L=16+r()*70;
    g.strokeStyle='rgba(30,48,40,'+(.10+r()*.26).toFixed(3)+')';
    g.lineWidth=1+r()*2.4;
    g.beginPath();g.moveTo(cx,cy);
    g.quadraticCurveTo(cx+Math.cos(ang)*L*.5+(r()-.5)*10,cy+Math.sin(ang)*L*.5,
                       cx+Math.cos(ang)*L,cy+Math.sin(ang)*L);
    g.stroke();
  }
  for(i=0;i<300;i++){
    g.fillStyle='rgba(26,42,34,'+(.12+r()*.28).toFixed(3)+')';
    g.beginPath();g.arc(r()*512,r()*512,1+r()*2.4,0,6.2832);g.fill();
  }
  var big=scNewC(1536,1536),res=scNewC(512,512);
  if(!big||!res){SC_INK=c;return c}
  var bgx=big.getContext('2d');
  for(var ox=0;ox<3;ox++)for(var oy=0;oy<3;oy++)bgx.drawImage(c,ox*512,oy*512);
  var rx=res.getContext('2d');rx.drawImage(big,512,512,512,512,0,0,512,512);
  SC_INK=res;return res;
}

function scGrain(x){
  var t=scNoiseTex();if(!t)return;
  x.save();x.globalCompositeOperation='overlay';x.globalAlpha=.20;
  x.fillStyle=x.createPattern(t,'repeat');x.fillRect(0,0,W,H);x.restore();
}
function scVignette(x){
  x.save();x.globalCompositeOperation='multiply';
  var g=x.createLinearGradient(0,0,W*.10,0);
  g.addColorStop(0,'rgba(214,180,124,0.22)');g.addColorStop(1,'rgba(255,255,255,1)');
  x.fillStyle=g;x.fillRect(0,0,W,H);
  g=x.createLinearGradient(W,0,W*.90,0);
  g.addColorStop(0,'rgba(214,180,124,0.22)');g.addColorStop(1,'rgba(255,255,255,1)');
  x.fillStyle=g;x.fillRect(0,0,W,H);
  g=x.createLinearGradient(0,0,0,H*.055);
  g.addColorStop(0,'rgba(232,200,146,0.10)');g.addColorStop(1,'rgba(255,255,255,1)');
  x.fillStyle=g;x.fillRect(0,0,W,H);
  x.restore();
}

/* ---------- 场景 ---------- */
var SC_FAR =['#4f7f92','#709ba3','#9bb4a4','#cec591','#f9dda0'];
var SC_FAR2 =['#3d7486','#5f929e','#8aaa9a','#cac18d','#f9dda0'];
var SC_MIDC =['#246068','#318073','#549267','#c3994f','#f6dca5'];
var SC_HAZE =['#1d6478','#318461','#649463','#d6983c','#f6dca5'];
var SC_NEAR =['#183d34','#22646d','#318461','#d6983c','#f6dca3'];
var SC_GREEN =['#184034','#29715d','#428559','#b99149','#f0d491'];
var SC_EARTH =['#485940','#687d48','#948148','#c99342','#f5d794'];

/* ================= 静态层：天空 / 山体 / 江面 / 纸纹（可离屏缓存，整幅一次）================= */
function scPaintStatic(x){
  scSky(x);

  /* ---- 远山 ---- */
  scMount(x,{base:.455,seed:3,jag:.20,ctrl:[[0,.315],[.02,.305],[.04,.295],[.055,.305],[.07,.285],[.085,.275],[.10,.29],[.115,.265],[.13,.25],[.145,.24],[.16,.255],[.175,.24],[.19,.23],[.205,.245],[.22,.255],[.235,.25],[.25,.27],[.265,.265],[.28,.285],[.295,.28],[.31,.30],[.325,.305],[.34,.32],[.36,.315],[.38,.335],[.40,.33],[.42,.345],[.44,.35]],
    cols:SC_FAR,a:.70,stroke:14,wash:5,strata:1,dot:6,tree:0,treeH:34,ink:.50});
  scMount(x,{base:.46,seed:5,jag:.20,ctrl:[[.30,.34],[.325,.33],[.35,.315],[.37,.325],[.39,.305],[.41,.30],[.43,.315],[.45,.30],[.47,.29],[.49,.305],[.51,.32],[.53,.305],[.55,.33],[.57,.325],[.59,.34],[.61,.325],[.63,.31],[.65,.325],[.67,.335],[.69,.325],[.71,.345],[.73,.34],[.75,.355],[.77,.35],[.78,.345]],
    cols:SC_FAR,a:.68,stroke:14,wash:5,strata:1,dot:6,tree:0,treeH:34,ink:.50});
  scMount(x,{base:.455,seed:7,jag:.20,ctrl:[[.64,.28],[.66,.265],[.68,.255],[.70,.24],[.72,.225],[.735,.235],[.75,.215],[.765,.20],[.78,.215],[.795,.205],[.81,.22],[.825,.235],[.84,.225],[.855,.24],[.87,.25],[.885,.26],[.90,.275],[.915,.265],[.93,.285],[.945,.295],[.96,.285],[.975,.30],[.99,.31],[1,.315]],
    cols:SC_FAR,a:.70,stroke:14,wash:5,strata:1,dot:6,tree:0,treeH:34,ink:.50});

  /* ---- 次远 ---- */
  scMount(x,{base:.50,seed:11,jag:.20,ctrl:[[0,.34],[.02,.325],[.04,.31],[.06,.32],[.08,.30],[.10,.285],[.12,.275],[.14,.265],[.155,.275],[.17,.26],[.19,.275],[.21,.295],[.23,.285],[.25,.305],[.27,.315],[.29,.33],[.31,.325],[.33,.345],[.35,.355],[.36,.36]],
    cols:SC_FAR2,a:.80,stroke:22,wash:6,strata:2,dot:8,tree:.06,treeH:40,tscale:.55,ink:.65});
  scMount(x,{base:.505,seed:13,jag:.20,ctrl:[[.40,.35],[.42,.335],[.44,.325],[.46,.34],[.48,.33],[.50,.315],[.52,.325],[.54,.31],[.56,.32],[.58,.335],[.60,.325],[.62,.345],[.64,.34],[.66,.355],[.68,.35],[.70,.36]],
    cols:SC_FAR2,a:.78,stroke:22,wash:6,strata:2,dot:8,tree:.06,treeH:40,tscale:.55,ink:.65});
  scMount(x,{base:.49,seed:17,jag:.20,ctrl:[[.86,.33],[.88,.315],[.90,.305],[.92,.315],[.94,.30],[.96,.29],[.98,.305],[1,.31]],
    cols:SC_FAR2,a:.80,stroke:22,wash:6,strata:2,dot:8,tree:.06,treeH:40,tscale:.55,ink:.65});

  /* ---- 中景 ---- */
  scMount(x,{base:.535,seed:23,jag:.24,peaks:5,cliff:.25,ctrl:[[.28,.40],[.30,.385],[.32,.37],[.34,.38],[.36,.365],[.38,.375],[.40,.36],[.42,.345],[.44,.355],[.46,.37],[.48,.36],[.50,.375],[.52,.365],[.54,.385],[.56,.375],[.58,.395],[.60,.40]],
    cols:SC_MIDC,a:.88,stroke:56,wash:12,strata:3,dot:24,rock:18,facet:16,crest:.28,tree:.20,treeH:56,tscale:.72,ink:1.0,lw:1.35});
  scMount(x,{base:.535,seed:27,jag:.24,peaks:6,cliff:.25,ctrl:[[.56,.38],[.58,.365],[.60,.35],[.62,.36],[.64,.345],[.66,.335],[.68,.33],[.70,.34],[.72,.355],[.74,.345],[.76,.365],[.78,.375],[.80,.37],[.82,.385]],
    cols:SC_MIDC,a:.88,stroke:56,wash:12,strata:3,dot:24,rock:18,facet:16,crest:.28,tree:.20,treeH:56,tscale:.72,ink:1.0,lw:1.35});
  scMount(x,{base:.52,seed:29,jag:.24,peaks:4,cliff:.25,ctrl:[[.86,.37],[.88,.355],[.90,.34],[.92,.35],[.94,.345],[.96,.33],[.98,.345],[1,.35]],
    cols:SC_MIDC,a:.84,stroke:46,wash:10,strata:3,dot:18,rock:14,facet:12,crest:.28,tree:.18,treeH:52,tscale:.7,ink:0.95,lw:1.3});

  /* ---- 水面 ---- */
  scWater(x);
  scRipple(x,2024,2600);

  /* ---- 左主山 ---- */
  var LMAIN=scRidge({base:.60,seed:31,jag:.13,ctrl:[[0,.204],[.006,.186],[.019,.168],[.031,.172],[.044,.258],[.056,.181],[.069,.188],[.081,.190],[.094,.205],[.106,.280],[.119,.246],[.131,.208],[.144,.196],[.156,.183],[.169,.178],[.181,.191],[.194,.194],[.206,.230],[.219,.236],[.231,.256],[.244,.270],[.256,.405],[.269,.238],[.281,.243],[.294,.284],[.310,.300],[.330,.325],[.345,.345]],cliff:.35,sharp:1});
  scReflect(x,LMAIN,'#3c6a66',.36,1);
  scMount(x,{ridge:scRidge({base:.60,seed:131,jag:.30,cliff:.30,sharp:1,peaks:9,ctrl:[[0,.204],[.006,.186],[.019,.168],[.031,.172],[.044,.258],[.056,.181],[.069,.188],[.081,.190],[.094,.205],[.106,.280],[.119,.246],[.131,.208],[.144,.196],[.156,.183],[.169,.178],[.181,.191],[.194,.194],[.206,.230],[.219,.236],[.231,.256],[.244,.270],[.256,.405],[.269,.238],[.281,.243],[.294,.284],[.310,.300],[.330,.325],[.345,.345]]}),cols:SC_NEAR,grev:1,a:1,seed:31,stroke:78,wash:15,strata:4,dot:47,rock:30,crest:.30,tree:0.270,treeH:96,tscale:1,slope:8,lw:2.5,ink:1.6,facet:32});

  /* ---- 右主山 ---- */
  var RMAIN=scRidge({base:.54,seed:33,jag:.13,ctrl:[[.615,.300],[.640,.300],[.660,.302],[.675,.288],[.691,.300],[.707,.213],[.723,.155],[.739,.151],[.755,.145],[.770,.124],[.786,.119],[.802,.104],[.818,.210],[.834,.150],[.850,.258],[.865,.122],[.881,.135],[.897,.197],[.913,.170],[.929,.190],[.945,.178],[.960,.180],[.976,.153],[.992,.168],[1,.175]],cliff:.35,sharp:1});
  scReflect(x,RMAIN,'#3c6a66',.30,2);
  scMount(x,{ridge:scRidge({base:.54,seed:133,jag:.30,cliff:.30,sharp:1,peaks:11,ctrl:[[.615,.300],[.640,.300],[.660,.302],[.675,.288],[.691,.300],[.707,.213],[.723,.155],[.739,.151],[.755,.145],[.770,.124],[.786,.119],[.802,.104],[.818,.210],[.834,.150],[.850,.258],[.865,.122],[.881,.135],[.897,.197],[.913,.170],[.929,.190],[.945,.178],[.960,.180],[.976,.153],[.992,.168],[1,.175]]}),cols:SC_HAZE,grev:1,a:1,seed:33,stroke:78,wash:15,strata:4,dot:47,rock:30,crest:.30,tree:0.270,treeH:96,tscale:1,slope:8,lw:2.5,ink:1.6,facet:32});

  /* ---- 左侧中景崖（亭） ---- */
  var LCLIFF=scRidge({base:.70,seed:35,jag:.30,ctrl:[[.09,.50],[.105,.485],[.12,.47],[.135,.45],[.15,.44],[.165,.455],[.18,.435],[.195,.41],[.21,.40],[.225,.415],[.24,.405],[.255,.42],[.27,.415],[.285,.44],[.30,.435],[.315,.46],[.33,.48],[.34,.49]],cliff:.7,sharp:1});
  scReflect(x,LCLIFF,'#35615d',.28,3);
  scMount(x,{ridge:LCLIFF,cols:SC_GREEN,grev:1,a:1,seed:35,stroke:70,wash:14,strata:3,dot:37,rock:22,crest:.40,tree:0.270,treeH:80,tscale:.95,slope:6,facet:20,lw:2.2,ink:1.3});

  /* ---- 左下土坡（前景） ---- */
  var LFG=scRidge({base:.99,seed:37,jag:.20,ctrl:[[0,.80],[.02,.78],[.04,.745],[.06,.735],[.08,.72],[.10,.70],[.125,.66],[.14,.63],[.155,.65],[.17,.655],[.185,.64],[.20,.665],[.215,.675],[.23,.67],[.245,.69],[.26,.685],[.275,.70],[.29,.71],[.305,.70],[.32,.72],[.335,.73],[.35,.745],[.365,.755],[.38,.76],[.40,.775]],cliff:.4,sharp:1});
  scReflect(x,LFG,'#5f6a4a',.24,4);
  scMount(x,{ridge:LFG,cols:SC_EARTH,grev:1,a:1,seed:37,stroke:84,wash:15,strata:3,dot:34,rock:26,crest:.33,tree:0.234,treeH:96,tscale:1.05,slope:6,facet:16});

  /* ---- 右侧瀑布山 ---- */
  var RHILL=scRidge({base:.86,seed:39,jag:.28,ctrl:[[.66,.66],[.675,.645],[.69,.63],[.705,.615],[.72,.62],[.735,.60],[.75,.585],[.765,.575],[.78,.56],[.795,.55],[.81,.565],[.825,.58],[.84,.57],[.855,.59],[.87,.585],[.885,.605],[.90,.60],[.915,.625],[.93,.615],[.945,.64],[.96,.65],[.97,.66]],cliff:.8,sharp:1});
  scMount(x,{ridge:RHILL,cols:SC_NEAR,grev:1,a:1,seed:39,stroke:74,wash:14,strata:3,dot:37,rock:24,crest:.40,tree:0.270,treeH:86,tscale:1,facet:18,lw:2.3,ink:1.3});

  /* ---- 右下前景 ---- */
  var RFG=scRidge({base:.99,seed:41,jag:.20,ctrl:[[.72,.76],[.735,.74],[.75,.72],[.765,.735],[.78,.70],[.795,.715],[.81,.69],[.825,.675],[.84,.69],[.855,.70],[.87,.695],[.885,.71],[.90,.70],[.915,.72],[.93,.715],[.945,.735],[.96,.74],[.975,.75],[.99,.755],[1,.76]],cliff:.45,sharp:1});
  scMount(x,{ridge:RFG,cols:SC_EARTH,grev:1,a:.86,seed:41,stroke:79,wash:14,strata:3,dot:33,rock:22,crest:.33,tree:0.234,treeH:86,tscale:1.055,facet:16});

  /* ---- 中间小岛 ---- */
  scMount(x,{base:.90,seed:43,jag:.20,ctrl:[[.28,.845],[.30,.835],[.32,.82],[.34,.805],[.36,.815],[.38,.80],[.40,.79],[.42,.785],[.44,.795],[.46,.805],[.48,.80],[.50,.815],[.52,.825]],
    cols:SC_GREEN,a:1,stroke:40,wash:8,strata:2,dot:14,tree:.28,treeH:64,tscale:.85});
  scMount(x,{base:.86,seed:45,jag:.20,ctrl:[[.50,.78],[.515,.77],[.53,.76],[.545,.745],[.56,.75],[.575,.735],[.59,.725],[.605,.73],[.62,.72],[.635,.725],[.65,.735],[.665,.73],[.68,.745],[.695,.755],[.70,.76]],
    cols:SC_GREEN,a:1,stroke:40,wash:8,strata:2,dot:14,tree:.28,treeH:64,tscale:.85});

  /* ---- 湖心小洲（浅滩） ---- */
  scMount(x,{base:.665,seed:47,jag:.16,ctrl:[[.295,.615],[.31,.608],[.325,.603],[.34,.610],[.355,.606],[.37,.616]],
    cols:SC_GREEN,a:.92,stroke:18,wash:4,strata:1,dot:5,tree:.20,treeH:40,tscale:.5});
  scMount(x,{base:.60,seed:49,jag:.16,ctrl:[[.35,.562],[.365,.556],[.38,.551],[.395,.558],[.41,.554],[.425,.562]],
    cols:SC_MIDC,a:.88,stroke:12,wash:3,strata:1,dot:3,tree:0});
  scMount(x,{base:.715,seed:51,jag:.16,ctrl:[[.415,.668],[.43,.662],[.445,.657],[.46,.664],[.475,.660],[.49,.668]],
    cols:SC_GREEN,a:.86,stroke:16,wash:3,strata:1,dot:4,tree:.14,treeH:34,tscale:.45});
  scMount(x,{base:.585,seed:53,jag:.16,ctrl:[[.455,.548],[.47,.542],[.485,.537],[.50,.544],[.515,.540]],
    cols:SC_MIDC,a:.84,stroke:10,wash:2,strata:1,dot:2,tree:0});
  scMount(x,{base:.63,seed:55,jag:.16,ctrl:[[.545,.592],[.56,.586],[.575,.581],[.59,.588],[.605,.584],[.62,.592]],
    cols:SC_MIDC,a:.86,stroke:10,wash:2,strata:1,dot:2,tree:0});

  /* ---- 远景水中小洲 ---- */
  scMount(x,{base:.575,seed:57,jag:.16,ctrl:[[.085,.535],[.10,.529],[.115,.524],[.13,.531],[.145,.527],[.16,.535]],
    cols:SC_MIDC,a:.78,stroke:10,wash:2,strata:1,dot:2,tree:0});
  scMount(x,{base:.615,seed:59,jag:.16,ctrl:[[.195,.578],[.21,.572],[.225,.567],[.24,.574],[.255,.570]],
    cols:SC_MIDC,a:.82,stroke:10,wash:2,strata:1,dot:2,tree:0});
  scMount(x,{base:.66,seed:61,jag:.16,ctrl:[[.075,.625],[.09,.618],[.105,.613],[.12,.620],[.135,.616],[.15,.624]],
    cols:SC_GREEN,a:.84,stroke:14,wash:3,strata:1,dot:4,tree:.16,treeH:34,tscale:.45});
  scMount(x,{base:.655,seed:63,jag:.16,ctrl:[[.595,.618],[.61,.612],[.625,.607],[.64,.614],[.655,.610],[.67,.618]],
    cols:SC_MIDC,a:.84,stroke:10,wash:2,strata:1,dot:2,tree:0});
  scMount(x,{base:.60,seed:65,jag:.16,ctrl:[[.70,.565],[.715,.559],[.73,.554],[.745,.561],[.76,.557]],
    cols:SC_MIDC,a:.80,stroke:10,wash:2,strata:1,dot:2,tree:0});
  scMount(x,{base:.72,seed:67,jag:.16,ctrl:[[.545,.682],[.56,.676],[.575,.671],[.59,.678],[.605,.674]],
    cols:SC_GREEN,a:.82,stroke:12,wash:2,strata:1,dot:3,tree:.12,treeH:30,tscale:.42});

  /* ---- 中景近岛（中间机位，补构图） ---- */
  scMount(x,{base:.760,seed:69,jag:.30,peaks:7,cliff:.40,ctrl:[[.398,.702],[.412,.692],[.428,.680],[.444,.688],[.460,.674],[.476,.682],[.492,.672],[.508,.684],[.524,.678],[.540,.691],[.556,.687],[.572,.700],[.588,.695],[.600,.704]],
    cols:SC_GREEN,a:.95,stroke:64,wash:14,strata:3,dot:26,rock:20,facet:18,crest:.30,tree:.34,treeH:60,tscale:.80,ink:1.05,lw:1.5});
  scMount(x,{base:.704,seed:71,jag:.28,peaks:5,cliff:.35,ctrl:[[.498,.646],[.512,.638],[.527,.630],[.542,.638],[.557,.632],[.572,.641],[.587,.635],[.600,.646]],
    cols:SC_MIDC,a:.92,stroke:52,wash:12,strata:3,dot:22,rock:16,facet:14,crest:.30,tree:.30,treeH:50,tscale:.70,ink:1.0,lw:1.35});

  scRipple(x,7799,900);
  scGrain(x);
  scVignette(x);
  x.save();x.globalCompositeOperation='multiply';x.fillStyle='rgb(253,243,228)';x.fillRect(0,0,W,H);x.restore();
  x.save();x.globalCompositeOperation='screen';x.globalAlpha=.70;x.fillStyle='#503018';x.fillRect(0,0,W,H);x.restore();
}

/* ================= 实体清单（顺序即遮挡顺序）================= */
function scMistEnt(id,cy,hh,a,seed,n,warm,xr){
  var y0=Math.max(0,(cy-hh*7)*H),y1=Math.min(H,(cy+hh*7)*H);
  var bx0=xr?Math.max(0,xr[0]*W-W*.26):0,bx1=xr?Math.min(W,xr[1]*W+W*.26):W;
  scEnt(id,'mist','云雾',[bx0,y0,bx1,y1],0.5,function(g){scMist(g,cy,hh,a,seed,n,warm,xr)});
}
function scBuildEnt(){
  if(SC_BUILT)return; SC_BUILT=true;
  var sx=SUN.xp/100*W, sy=SUN.yp/100*H, sr=110;
  scEnt('sun','sun','红日',[sx-sr*3.2,sy-sr*2.5,sx+sr*3.2,sy+sr*2.5],1,function(g){scSunDisc(g)});

  scMistEnt('mist-1',.200,.030,.34,101,4,0,[0,.14]);
  var cr=[[.402,.228,54,0],[.437,.205,46,1],[.475,.232,50,0],[.508,.212,44,1]];
  for(var i=0;i<cr.length;i++){(function(i){
    var k=cr[i],cx=k[0]*W,cy=k[1]*H,s=k[2];
    scEnt('crane-'+(i+1),'crane','飞鹤',[cx-s*.75,cy-s*.85,cx+s*.75,cy+s*.35],1,function(g){scCrane(g,cx,cy,s,k[3])});
  })(i)}
  scMistEnt('mist-2',.170,.030,.36,202,6,0,[.72,1]);
  scMistEnt('mist-3',.300,.026,.24,303,3,0,[.17,.26]);
  scMistEnt('mist-4',.350,.026,.20,404,5,0,[.36,.56]);
  scMistEnt('mist-5',.340,.026,.20,505,4,0,[.80,.99]);
  scMistEnt('mist-6',.600,.020,.40,606,2,0,[.20,.28]);
  scMistEnt('mist-7',.580,.022,.34,707,3,0,[.78,.90]);
  scMistEnt('mist-8',.680,.020,.20,808,5,0,[.42,.62]);
  scMistEnt('mist-9',.680,.020,.30,909,2,0,[.20,.28]);
  scMistEnt('mist-10',.780,.018,.26,1010,2,0,[.36,.44]);
  scMistEnt('mist-11',.840,.022,.22,1111,4,0,[.78,.98]);
  scMistEnt('mist-12',.760,.018,.30,1212,2,0,[0,.06]);
  scMistEnt('mist-13',.840,.020,.30,1313,2,0,[0,.07]);
  scMistEnt('mist-14',.460,.020,.28,1414,2,0,[0,.10]);
  scMistEnt('mist-15',.520,.018,.28,1515,2,0,[.05,.13]);
  scMistEnt('mist-16',.520,.018,.28,1616,2,0,[.15,.23]);
  scMistEnt('mist-17',.450,.018,.26,1717,2,0,[.80,.93]);

  var fl=[[.232,.43,.525,.016,71],[.845,.655,.795,.026,72]];
  for(i=0;i<fl.length;i++){(function(i){
    var k=fl[i],cx=k[0]*W,yt=k[1]*H,yb=k[2]*H,wd=W*k[3];
    scEnt('fall-'+(i+1),'fall','瀑布',[cx-wd*2.6,yt,cx+wd*2.6,Math.min(H,yb+wd*1.3)],1,function(g){scFall(g,cx,yt,yb,wd,k[4])});
  })(i)}

  var bw=W*.026;
  scEnt('bridge','bridge','拱桥',[.645*W-bw*.4,.615*H-bw*.55,.735*W+bw*.4,.615*H+bw*1.2],1,function(g){scBridge(g,.645*W,.735*W,.615*H,bw,7)});
  var ps=W*.021;
  scEnt('pavilion','pavilion','山亭',[.237*W-ps*1.15,.402*H-ps*1.85,.237*W+ps*1.15,.402*H+ps*.15],1,function(g){scPavilion(g,.237*W,.402*H,ps)});

  var pl=[[.115,.715,.022,81,.15],[.238,.675,.018,83,-.2],[.712,.675,.019,85,.2],[.058,.500,.014,87,.1],[.145,.465,.015,89,-.15],[.300,.700,.013,91,.2],[.352,.735,.014,93,-.1],[.470,.635,.013,95,.15],[.560,.700,.013,97,-.2],[.690,.760,.015,99,.1],[.828,.720,.014,101,-.1],[.905,.560,.013,103,.2]];
  for(i=0;i<pl.length;i++){(function(i){
    var k=pl[i],bx=k[0]*W,by=k[1]*H,sc=W*k[2];
    scEnt('plum-'+(i+1),'plum','红梅',[bx-sc*2.6,by-sc*3.4,bx+sc*2.6,by+sc*.2],1,function(g){scPlum(g,bx,by,sc,k[3],k[4])});
  })(i)}
  var rt=W*.020;
  scEnt('redtree','redtree','红叶',[.755*W-rt*.95,.715*H-rt*1.25,.755*W+rt*.95,.715*H+rt*.2],1,function(g){scRedTree(g,.755*W,.715*H,rt,91)});

  var ds=W*.0052;
  scEnt('deer','deer','白鹿',[.755*W-ds*2.2,.268*H-ds*3.0,.755*W+ds*2.2,.268*H+ds*.8],1,function(g){scDeer(g,.755*W,.268*H,ds,61)});

  var bs=W*.0155;
  scEnt('boat','boat','渔舟',[.44*W-bs*1.6,.60*H-bs*.8,.44*W+bs*1.6,.60*H+bs*1.3],1,function(g){scBoat(g,.44*W,.60*H,bs)});

  for(i=0;i<SC_PINES.length;i++){(function(i){
    var k=SC_PINES[i],x=k[0],y=k[1],h=k[2];
    scEnt('pine-'+(i+1),'pine','松',[x-h*.95,y-h*1.10,x+h*.95,y+8],1,function(g){scPine(g,x,y,h,mkRng(7001+i*977))});
  })(i)}
}

function scPaintEnt(x){
  scBuildEnt();
  for(var i=0;i<SC_ENT.length;i++){
    var e=SC_ENT[i],s=scEntSprite(e);
    if(!s)continue;
    x.drawImage(s,e.box[0],e.box[1],e.box[2]-e.box[0],e.box[3]-e.box[1]);
  }
}

/* 兼容旧入口：静态层 + 实体层整幅渲染（node 预览/截图用） */
function scScene(ctx,vw,vh){
  ctx.save();ctx.setTransform(vw/W,0,0,vh/H,0,0);
  scPaintStatic(ctx);scPaintEnt(ctx);ctx.restore();
}

window.QL_SCENE = {
  W: W, H: H,
  /* 静态层：天空 / 山体 / 江面 / 纸纹，整幅一次画进离屏缓存 */
  drawStatic: function(ctx){ scPaintStatic(ctx); },
  /* 实体层：红日 / 云雾 / 飞鹤 / 瀑布 / 桥亭 / 梅 / 渔舟 / 松，逐帧按 id 独立绘制 */
  drawEntities: function(ctx, t){ scPaintEnt(ctx, t || 0); },
  /* 一次性整幅渲染（预览、截图用） */
  render: function(ctx, vw, vh){ scScene(ctx, vw, vh); },
  entities: function(){ scBuildEnt(); return SC_ENT; }
};
})();
