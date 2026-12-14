'use strict';
// 从 LB-01 剧场的墨、纸、H 段抽出 H12 一镜，按原坐标重绘，略去 WebGL 印刷后期。
window.Layers = (() => {
const SHOTS = [{sid:'H12', a:10113, b:10168}];
const K900={},K750={},S900={};
const S600={"え":"M710 -34Q653 -34 620 -24Q586 -13 570 11Q553 35 546 74Q541 101 537 130Q532 160 527 187Q523 210 510 223Q498 235 476 235Q451 235 428 223Q406 211 385 190Q356 165 329 133Q302 100 278 69Q255 38 236 14Q223 -4 209 -14Q196 -24 178 -24Q161 -24 148 -12Q135 -1 135 19Q135 40 141 54Q148 69 159 81Q171 93 186 107Q207 127 238 156Q269 184 302 214Q334 244 359 267Q397 303 437 342Q477 382 511 417Q545 453 565 475Q579 491 573 498Q567 505 548 500Q530 496 500 485Q470 474 438 461Q406 448 379 435Q356 422 343 410Q331 399 313 399Q289 399 268 411Q246 423 232 441Q217 460 211 476Q205 492 206 509Q208 526 211 543L226 547Q238 525 254 509Q269 494 286 494Q302 494 337 500Q372 507 414 516Q455 525 493 535Q531 545 554 551Q573 556 582 565Q591 574 604 574Q616 574 634 567Q653 560 671 548Q688 536 700 522Q713 508 713 493Q713 482 701 474Q690 465 674 457Q657 448 639 437Q623 426 598 406Q573 387 545 363Q517 339 490 314Q463 290 443 270Q457 274 474 275Q491 277 506 277Q536 277 558 261Q581 245 590 215Q597 191 604 162Q612 133 618 112Q626 81 640 69Q654 56 683 56Q722 56 747 59Q772 63 788 67Q804 71 816 74Q829 78 843 78Q876 78 898 63Q920 48 920 25Q920 7 901 -5Q882 -16 850 -23Q819 -29 782 -32Q744 -34 710 -34ZM374 642Q405 655 436 670Q467 685 489 696Q471 701 442 711Q414 722 382 744Q350 767 322 808L334 820Q384 787 428 772Q471 757 515 756Q542 756 558 761Q574 765 587 765Q606 765 626 756Q645 746 658 730Q671 714 671 694Q671 681 661 671Q652 661 630 661Q609 661 591 663Q573 664 553 663Q532 662 500 655Q468 647 436 638Q404 629 382 623Z","よ":"M368 -45Q314 -45 272 -30Q230 -15 205 13Q181 42 181 82Q181 134 216 166Q252 199 309 215Q367 231 434 231Q515 231 581 213Q647 195 696 172Q730 156 764 133Q799 111 822 84Q845 57 845 27Q845 6 834 -3Q824 -13 806 -13Q786 -13 764 5Q743 23 713 50Q682 78 634 105Q585 133 523 152Q461 171 384 171Q336 171 301 160Q266 149 246 131Q227 113 227 91Q227 65 255 48Q282 31 331 31Q389 31 422 46Q455 60 469 90Q482 121 482 169Q482 192 481 223Q480 253 479 286Q477 319 475 352Q474 385 472 415Q471 445 471 469Q470 491 469 524Q469 557 468 591Q467 625 466 651Q464 677 463 686Q462 701 456 709Q450 717 437 722Q421 729 401 733Q380 737 364 739L363 755Q381 764 404 772Q427 781 450 781Q481 781 511 769Q542 757 562 740Q581 723 581 707Q581 690 573 678Q564 667 558 646Q554 633 550 608Q547 583 544 555Q542 526 540 499Q539 471 539 451Q539 434 540 407Q540 380 542 348Q543 315 545 283Q547 251 550 223Q554 188 559 162Q563 136 563 102Q563 72 553 45Q542 18 519 -2Q496 -22 459 -34Q422 -45 368 -45ZM620 475Q603 475 583 482Q563 489 546 499Q528 509 516 517L515 548Q528 546 540 545Q551 544 560 544Q584 544 621 550Q658 557 686 567Q711 576 726 584Q740 591 748 591Q768 591 785 587Q803 582 814 572Q825 562 825 544Q825 532 817 522Q808 511 787 503Q774 499 746 492Q719 485 685 480Q652 475 620 475Z"};
const CELS={"DF07":{"w":1254,"h":1254,"use":["M26","DF07"],"eye":[646,491],"lip":[643,649],"chin":[641,864],"sha":"501c1c6bdb86d1df80f6abefa4f14283be7b7f1e10eebb599bd33ac548280d6f"},"M26a":{"w":1254,"h":1254,"use":["M26","DF07"],"eye":[646,491],"lip":[644,649],"zone":[[560,585,734,720]],"sha":"841ce81050597a018bad1c8e341e4209dda69a8b3078c9643a8c75e795976b1c"}};
const W=1920,H=1080,PI=Math.PI,TAU=2*PI,rad=PI/180;
const INK='#171424',PAPER='#f6f1de',SUN='#fffbed',COB='#2545d7',DEEP='#172467',
  YEL='#ffda27',RED='#ee412c',ASH='#ccc7b6',TIN='#928b83',SH='#29245a54',EDGE='#4b4965';
const {sin,cos,pow,floor,round,ceil,min,max,abs,sqrt,hypot,exp,sign}=Math;
const clamp=(x,l=0,h=1)=>max(l,min(h,x)), lerp=(a,b,t)=>a+(b-a)*t,
   mix2=(a,b,t)=>[lerp(a[0],b[0],t),lerp(a[1],b[1],t)],
   smooth=x=>(x=clamp(x),x*x*(3-2*x)), out=x=>1-(1-clamp(x))**3, into=x=>clamp(x)**3,
   linear=x=>clamp(x),steep=t=>t<=0?0:t>=1?1:1-exp(-6.5*t)*cos(8*t),
   tr=(x,a,b)=>b===a? +(x>=a):clamp((x-a)/(b-a)),
   hash=n=>(n=sin(n*12.813+1.242)*35321.14,n-floor(n));
let f=0,shot=SHOTS[0],r=0,u=0,c=null,q=1,trace=null;
const T=(a,b,fn=smooth)=>fn(tr(f,a,b)), L=(a,b)=>tr(f,a,b), E=(a,b)=>T(a,b,out),
  tween=(a,b,p,z,fn=smooth)=>lerp(p,z,T(a,b,fn)), span=(a,b)=>f>=a&&f<b,
  tap=(a,d=16)=>f>=a&&f<a+d?1-E(a,a+d):0,
  hit=(a,d=14)=>f>=a&&f<a+d?sin(PI*L(a,a+d))**1.2:0,
  ring=(a,d=48,N=1.3)=>span(a,a+d)?sin(TAU*N*(f-a)/d)*exp(-3*(f-a)/d)*(1-L(a,a+d)):0,
  at=(...kv)=>{let i=0;for(;i<kv.length-2&&f>=kv[i+2];i+=2){}return kv[i+1]},
  track=(...kv)=>{if(f<kv[0])return kv[1];for(let i=2;i<kv.length;i+=2)if(f<=kv[i])return tween(kv[i-2],kv[i],kv[i-1],kv[i+1]);return kv.at(-1)};
const flags=new Set(), hide=id=>flags.has(id);
const note=(k,v=1)=>{if(trace)(trace[k]??=[]).push(v)};
function surface(w,h,settings={}){let a=document.createElement('canvas');a.width=w;a.height=h;return a.getContext('2d',settings)}
function using(g,fn){let base=c;c=g;c.save();try{return fn()}finally{c.restore();c=base}}
function group(fn){c.save();try{return fn()}finally{c.restore()}}
function put(x,y,s,fn,angle=0,sy=s){if(abs(s*sy)<.000001)return;group(()=>{c.translate(x,y);if(angle)c.rotate(rad*angle);c.scale(s,sy);fn()})}
function about(x,y,s,fn,a=0){put(x,y,s,()=>{c.translate(-x,-y);fn()},a)}
function faded(a,fn){if(a<=0)return;if(a>=1)return fn();group(()=>{c.globalAlpha*=a;fn()})}
function box(x,y,w,h,co){c.fillStyle=co;c.fillRect(x,y,w,h)}
function oval(x,y,w,h,co){c.fillStyle=co;c.beginPath();c.ellipse(x,y,w,h,0,0,TAU);c.fill()}
function shape(p,color=null,edge=null,width=1,rule='nonzero'){if(typeof p==='string')p=new Path2D(p);if(color){c.fillStyle=color;c.fill(p,rule)}if(edge){c.strokeStyle=edge;c.lineWidth=width;c.stroke(p)}return p}
function poly(pts,color,edge=null,d=1,closed=true){
  if(!pts.length)return; let p=new Path2D();p.moveTo(...pts[0]);for(let i=1;i<pts.length;i++)p.lineTo(...pts[i]);
  if(closed)p.closePath();return shape(p,color,edge,d)
}
const stroke=(pts,color,d=2)=>poly(pts,null,color,d,false);
function clip(p,fn){group(()=>{c.clip(typeof p==='string'?new Path2D(p):p);fn()})}
function crop(x,y,w,h,fn){if(w<=0||h<=0)return;let p=new Path2D();p.rect(x,y,w,h);clip(p,fn)}
function grad(x1,y1,x2,y2,stops){let g=c.createLinearGradient(x1,y1,x2,y2);stops.forEach((s,i)=>Array.isArray(s)?g.addColorStop(...s):g.addColorStop(i/(stops.length-1),s));return g}
function shadow(dx,dy,fn,color=SH,blur=0){
  group(()=>{let m=c.getTransform(),s=hypot(m.a,m.b);c.shadowOffsetX=dx*s;c.shadowOffsetY=dy*s;c.shadowBlur=blur*s;c.shadowColor=color;fn()})
}
// 笔画中心用日文字体的 1000 em 方框，保留浊点。竖排长音独立转向。
const fonts={K:K900,k:K750,S:S900,s:S600},inkpaths=new Map();
function glyph(a,x,y,z,color=INK,font='K',o={}){
  if(!a||a==='　'||a===' '||z<=0||o.alpha===0)return;
  if(a==='唱')throw Error('此处只能用三张纸');
  let k=font+a;if(!inkpaths.has(k)){
    if(!fonts[font]?.[a])throw Error('缺字形 '+k);
    inkpaths.set(k,new Path2D(fonts[font][a]))
  }
  const small=o.v&&'ィぇゅッャぁゃっょ'.includes(a),long=o.v&&a==='ー';
  const shift=small?z*.14:0;note('字', [a,x,y,z,font]);
  group(()=>{c.translate(x+shift,y-shift);if(o.a||long)c.rotate(((o.a||0)+(long?90:0))*rad);
    c.scale(z/1000*(o.sx??1),-z/1000*(o.sy??1));
    if(o.lean)c.transform(1,0,o.lean,1,0,0);
    c.translate(-500,-378);if(o.alpha!=null)c.globalAlpha*=clamp(o.alpha);
    const p=inkpaths.get(k);c.lineJoin='round';
    if(o.outline){c.strokeStyle=o.outline;c.lineWidth=(o.sw||2)*1000/z;c.stroke(p)}
    if(color){c.fillStyle=color;c.fill(p)}
  })
}
// 短词的起笔、出纸、走向，全部由各镜的声点触发。坐标是第一字中心。
function type(t,x,y,z,o={}){
  if(!t||hide('P12')||hide('words'))return;
  const v=o.v, gs=Array.from(t),sz=o.gap??z*(v?.968:.969),dy=o.dy||0,dx=o.dx||0;
  const start=o.start??-300,delta=o.step??2,d=o.dur??9;
  if(f<start||f>=(o.end??1e9))return;
  put(x,y,1,()=>{
    let n=o.align==='mid'?-(gs.length-1)/2:o.align==='end'?1-gs.length:0;
    gs.forEach((a,i)=>{
      let st=o.on?.[i]??(start+delta*i);if(f<st)return;
      let w=d?out((f-st+1)/d):1,tx=(i+n)*(v?dx:sz), ty=(i+n)*(v?sz:dy);
      const px=tx+(1-w)*(o.flyX??(v?0:-z*.23)),py=ty+(1-w)*(o.flyY??(v?-z*.34:0));
      function single(){glyph(a,px,py,z*(1+(o.punch||0)*(1-w)),Array.isArray(o.co)?o.co[i]:(o.co??INK),o.font??'K',{...o,a:o.turn||0})}
      if(w>=1||o.free)single();else if(v)crop(tx-z*.85,ty-z*.58,1.7*z,z*(.24+.93*w),single);else crop(tx-z*.65,ty-z*.8,z*(.30+.99*w),z*1.6,single)
    })
  },o.a||0)
}
const vert=(t,x,y,z,o={})=>type(t,x,y,z,{...o,v:true});
function dash(x,y,length,width,color,angle=0){put(x,y,1,()=>poly([[0,-width*.43],[length,-width*.55],[length+width*.09,width*.48],[-width*.018,width*.5]],color),angle)}

const pics={};
function CELLSafe(id){let g=CELS[id];if(!g)throw Error('未采用 '+id);return g}
function pivot(id,key){return Array.isArray(key)?key:CELLSafe(id)[key]||[CELS[id].w*.5,CELS[id].h*.5]}
const LAYERS={M26a:[[560,585,734,720]]};
function inkCel(id,diffs=[]){
 c.drawImage(pics[id],0,0);
 for (const key of diffs) {
    for(const [x,y,w,h] of LAYERS[key]) crop(x,y,w,h,()=>c.drawImage(pics[key],0,0));
 }
}
function cel(id,x,y,s,key='eye',o={}){
  const p=pivot(id,key);
  if(s<=0)throw Error('不得翻转演员');
  const a=(o.a||0)*rad;
  const locate=tag=>{let [u,v]=pivot(id,tag);u-=p[0];v-=p[1];return [x+(u*cos(a)-v*sin(a))*s,y+(u*sin(a)+v*cos(a))*s]};
  function draw(){put(x,y,s,()=>{c.translate(-p[0],-p[1]);inkCel(id,o.diff,o.stencil)},o.a)}
  if(o.shadow)shadow(o.shadow[0],o.shadow[1],draw,o.shadow[2],o.shadow[3]);else draw();
  return locate
}
function lightCut(y,slope=0,d=150,alpha=.29,x1=-700,x2=2600,co='#211957'){
  faded(alpha,()=>poly([[x1,y+slope*(x1-960)],[x2,y+slope*(x2-960)],[x2,y+slope*(x2-960)+d],[x1,y+slope*(x1-960)+d]],co))
}
function sky(horizon=1230,back=0,pan=0){
 if(hide('P09'))return box(0,0,W,H,PAPER);
 box(0,0,W,H,grad(0,-100,210,H,['#203acb',COB,'#3458e6']));
 faded(back,()=>box(0,0,W,H,grad(0,0,0,H,[DEEP,'#2139a5'])));
 if(horizon>H+90)return;
 put(0,horizon,1,()=>{
  poly([[-300,12],[2220,-6],[2200,185],[-200,169]],'#acaec2');
  poly([[-300,12],[2220,-6],[2220,23],[-300,43]],'#dee0e2');
  stroke([[-30,41],[1995,26]],EDGE,3);
  stroke([[-30,13],[1930,-3]],SUN,5);
  for(let i=-2;i<5;i++){
    let x=(pan%660)+660*i;stroke([[x,40-x*.007],[x+36,146]],'#8287ad',2)
  }
 })
}
function stock(x,y,w,h,light=1){
 box(x,y,w,h,grad(x,y,x+w*.88,y+h,[SUN,PAPER,'#efe9d6']));
 if(light<1)faded(1-light,()=>box(x,y,w,h,DEEP))
}
function ruled(x,y,w,h,z,co=INK,center=false){
 // P01、P06、P07。四笔分别落墨，两处交笔有出锋。
 put(x,y,1,()=>{
  poly([[-.03*z,-.03*z],[w,-.02*z],[w+.07*z,.94*z],[w*.32,1.02*z],[-.01*z,.98*z]],co);
  poly([[-.05*z,.02*z],[.94*z,.1*z],[1.03*z,h*.48],[.96*z,h+.035*z],[.03*z,h+.07*z]],co);
  poly([[w-1.09*z,.06*z],[w+.02*z,-.06*z],[w-.01*z,h+.06*z],[w-1.045*z,h+.08*z]],co);
  poly([[0,h-.99*z],[w-.07*z,h-1.09*z],[w,h-.07*z],[w*.16,h+.02*z],[-.02*z,h+.03*z]],co);
  if(center)poly([[.56*z,h*.50-.437*z],[w-.63*z,h*.49-.426*z],[w-.35*z,h*.50+.43*z],[.36*z,h*.50+.49*z]],co)
 })
}
function outerEdge(x,y,w,h,gap=28){
 poly([[x+w-4,y-1],[x+w+gap,y+gap*.6],[x+w+gap*.89,y+h+gap],[x+gap,y+h+gap],[x,y+h],[x+w,y+h]],'#15144180')
}
function outlinePage(w,h,{kind='',amount=1,remove=true,back=false}={}){
 let points=[[0,0],[w,0],[w,h],[0,h]];
 if(kind==='甲')points=[[0,0],[w-w*.17*amount,0],[w,w*.17*amount],[w,h],[0,h]];
 if(kind==='乙'&&remove)points=[[0,0],[w,0],[w,h-w*.148],[w*.958,h-w*.105],[w*.962,h-w*.089],[w*.919,h-w*.072],[w*.87,h],[0,h]];
 return back?points.map(([x,y])=>[w-x,y]):points
}
function turnedEar(w,h,k,back=false){
 if(k<=.00001)return;
 put(back?0:w,0,back?-1:1,()=>{
   let t=w*.17*k;
   poly([[-t,0],[-t*.965,t*1.16],[t*.01,t]],'#30295255');
   poly([[-t,0],[-t*1.06,t*.94],[0,t]],grad(-t*.36,t*.42,-t,t,[ASH,'#fffef7','#e3dfd5']));
   stroke([[-t,0],[0,t]],'#fffdf4',w*.005);
   stroke([[-t*.985,0],[-t*.99,t*.17]],'#8883a0',max(1,w*.002))
 },0,1)
}
function leaf(x,y,w,h,o={},draw=null){
 let {kind='',amount=1,remove=true,back=false,side=0,frame=true,z=.073,m=.054,co=INK}=o;
 if(hide(kind==='甲'?'P06':kind==='乙'?'P07':kind==='样'?'P08':'P01'))return;
 put(x,y,1,()=>{
   const p=outlinePage(w,h,o);
   if(side)poly(p.map(([x,y])=>[x+side*.33,y+side]),o.sideColor||'#4a4763');
   let clipPath=poly(p,PAPER);
   clip(clipPath,()=>{
    stock(0,0,w,h,o.light??1);
    if(draw&&!back)draw(w,h);
    if(frame)ruled(m*w,m*w,w-2*m*w,h-2*m*w,w*z,co,back);
    if(o.tone)box(0,0,w,h,o.tone);
   });
   if(kind==='甲')turnedEar(w,h,amount,back);
   if(kind==='乙'&&remove)stroke(p.slice(2,-1),SUN,w*.0043);
 })
}
function H12(){
    sky();
    // 画幅在此机位四边锁死。背字竖笔到口 47 px，两行间 25 px。
    let load=T(10160,10168),breathe=hit(10127,37);
    if(!hide('P01')){
      outerEdge(445,316,423,401,12-5*load);
      stock(445,316,423,401);
      crop(498,367,319,311,()=>{
         cel('DF07',659,479+1.8*breathe,.343+.009*load,'eye',{diff:f<10130?['M26a']:[]});
         lightCut(346-load*12,-.09,52,.099,390,843);
      });
      ruled(470,339,377,355,44);
      note('口',[470,339,377,355,44])
    }
    for(let [kind,yy] of [['甲',154],['乙',532]]){
      if(hide(kind==='甲'?'P06':'P07'))continue;
      let x=881,y=yy-13,w=522,h=379;
      leaf(x,y,w,h,{kind,back:true,m:13/w,z:44/w,side:7-load*3,sideColor:'#162579'});
      note(kind,[894,yy,496,353,44])
    }
    // 机件亮舌寸止于外缘。走纸槽与黑竖错开。
    if(!hide('P05')){
      for(let [x,y,m] of [[894,207,1],[874,827,-1]])put(x,y,.31,()=>{
        poly([[-34,-29],[6,-29],[72,-3],[69,21],[-30,9]],'#878698');
        stroke([[-27,-25],[12,-25],[61,-3]],ASH,8)
      },0,m*.34)
    }
    vert('えよ',1687,428,138,{font:'s',gap:167,co:SUN,on:[10134,10145],flyY:26,step:2,dur:9})
 }

let ready=false;
const loading=Promise.all(Object.keys(CELS).map(async id=>{
 const image=new Image(); image.src='layers/'+id+'.png';
 await image.decode();pics[id]=image;
})).then(()=>{ready=true;return true}).catch(()=>false);
function draw(canvas,n,hidden=[]){
 if(!ready||n<10113||n>10167)return false;
 c=canvas.getContext('2d'); c.reset(); f=n; flags.clear();
 hidden.forEach(k=>flags.add(k));
 H12();return true;
}
return {draw,loading};
})();
