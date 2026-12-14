'use strict';
const notes = {
  A1:['嘴比她先上班','第一口气，脸上的笑能不能比人先醒？','眼皮跟着吸气抬起。画在黑纸条上的嘴纹丝不动，右端两个缺齿向镜头翘起。'],
  C5:['救下第一天','怎样让一次踢腿改变后面的剧情？','F2705 靴尖还留着缝。F2706 前掌才碰纸，纸晚半步弯起来。这一脚改变废页的去向。'],
  E4:['第二次只落一角','旋律又唱了一遍，能把第一次的画面重放吗？','上一段她已经用肘抵出缺口。这次只让小角落下，第二张纸沿缺口撕开，留下与折角不同的形状。'],
  E9:['两张嘴同时开口','人声跨过段界，上一张脸何时能退？','F6367 新声抢进，F6386 换段。旧声到 F6433 仍在，画面给两个侧脸各留了一张嘴。'],
  G2:['绕到昨天背面','怎样让观众提前认出两张旧纸？','低音独走时绕到背面，先让人看清挂点，再看两张纸背面的横线。转到正面时特意错开它们。'],
  H7:['先闭嘴，再揭笑','同一组三声，为什么到这里才揭开纸条？','辅音换成了需要先闭唇的声音。F9659 抿唇，F9697 胶面过中点，F9725 左端离开。'],
  H12:['只许用三张纸写「唱」','少留任何一天，这个字还能成立吗？','口框与两张旧历从 F10113 对齐到 F10167。下一格纸面迎着镜头鼓起。切到拆字页，试着撤去一张纸。'],
  I7:['捉、对、压','揭下来的笑，能不能在结尾再用一次？','F11040 捉住，F11068 对边，F11098 压牢。手离开后，笑弧留在两张纸的接缝上。'],
  J7:['印照落，笑换了地方','机器照常报喜，她到底改变了什么？','F12168 盖章。她仍在同一个位置，嘴不再跟着笑。往右看，纸条的两个缺齿还在。F12332 起定格。']
};
const $ = id => document.getElementById(id);
const video=$('film'), rail=$('seek'), byId=id=>shots.find(s=>s.id===id);
const pads=n=>String(n).padStart(5,'0');
let resume=false, mode='', id='H12', n=10150, first=10058, last=10218, clock=false, turn=0, ready=false;
const keys=['cuts','shots','layers'];
const toggles=[...document.querySelectorAll('#layers input')];
const asTime=n=>[Math.floor(n/3600),Math.floor(n/60)%60,n%60].map(x=>String(x).padStart(2,'0')).join(':');
function note(slate,description){
 $('slate').textContent=slate;
 for(const [i,k] of ['line','prompt','answer'].entries())$(k).textContent=description[i];
}
function err(message=''){
 $('fault').textContent=message;
 $('fault').hidden=!message;
}
function active(){
 for (const k of keys) $(k+'Tab').setAttribute('aria-pressed',mode===k);
 for(const b of $('letters').children)b.setAttribute('aria-current',b.textContent===id[0]);
 const row=$('list').querySelector('[data-id="'+id+'"]');
 if(row){
   row.setAttribute('aria-current','true');
   const p=$('list'), a=row.getBoundingClientRect(), b=p.getBoundingClientRect();
   if(a.bottom>b.bottom || a.top<b.top)p.scrollTop+=a.top-b.top-p.clientHeight*.4;
 }
}
function rows(){
 const el=$('list');el.replaceChildren();
 const items=mode==='cuts'?cuts.map(([k,a,b,f])=>[k,notes[k][0],f]):shots.filter(s=>s.id[0]===id[0]).map(s=>[s.id,s.title,s.start]);
 for(const [k,desc,frame] of items){
   const btn=document.createElement('button');btn.dataset.id=k;
   for(const [tag,t] of [['b',k],['span',desc],['time',pads(frame)]]){
     const e=document.createElement(tag);e.textContent=t;btn.append(e);
   }
   btn.onclick=()=>{select(mode,k);if(innerWidth<941)$('picture').scrollIntoView({block:'start'})};
   el.append(btn);
 }
}
function tick(value){
 n=Math.max(first,Math.min(last,value));rail.value=n;
 $('time').textContent=clock?asTime(n):'F'+pads(n);
 $('time').title=clock?'切换为帧号':'切换为时码（分、秒、帧）';
 rail.setAttribute('aria-valuetext','F'+n);
 $('prev').disabled=n<=first;$('next').disabled=n>=last;
 if(mode==='layers')Layers.draw($('canvas'),n,toggles.filter(e=>!e.checked).map(e=>e.value));
}
function paused(){
 setIcon($('play'),'play',resume && n<last?'从当前帧继续播放':'从片段开头播放','空格');
}
function stop(){turn++;video.pause();paused()}
function frame(value){
 resume=true;stop();tick(value);paused();
 if(mode==='cuts'&&video.readyState>0&&ready)video.currentTime=(n-first+.5)/60;
}
function play(){
 if(mode==='shots'||!ready)return;
 if(mode==='cuts'&&!video.paused || mode==='layers'&&$('play').dataset.svg==='pause'){frame(n);return}
 const token=++turn, origin=resume && n<last?n:first;
 setIcon($('play'),'pause','暂停','空格');
 if(mode==='layers'){
   const start=performance.now();tick(origin);
   const draw=t=>{if(token!==turn)return;tick(origin+Math.floor((t-start)*.06));if(n<last)requestAnimationFrame(draw);else paused()};
   requestAnimationFrame(draw);
 }else{
   video.currentTime=(origin-first)/60;tick(origin);
   video.play().then(()=>{
     const draw=()=>{if(token!==turn||video.paused)return;tick(first+Math.floor(video.currentTime*60+.00001));requestAnimationFrame(draw)};
     requestAnimationFrame(draw);
   }).catch(e=>{if(token===turn){paused();err('片段未能播放，请确认完整解压后使用 Chrome 或 Edge。')}});
 }
}
function enable(yes){
 ready=yes;
 for(const el of [$('play'),rail,$('surface')])el.disabled=!yes;
 if(!yes)$('prev').disabled=$('next').disabled=true;
}
function select(view,k){
 resume=false;stop();enable(false);err();$('warning').hidden=true;
 mode=view;id=k;$('needle').value=id;
 const isShot=view==='shots',layer=view==='layers';
 $('pageTurn').hidden=!isShot;$('transport').hidden=isShot;
 $('canvas').hidden=!layer;$('still').hidden=!isShot;video.hidden=view!=='cuts';
 $('list').hidden=layer;$('layers').hidden=!layer;$('surface').hidden=isShot;
 for(const b of toggles)b.checked=true;
 if(!layer)rows();active();
 const token=turn;
 if(isShot){
   const s=byId(id);
   $('mid').textContent='定格 F'+pads(s.still);
   $('still').src='frames/'+id+'.webp';$('still').alt=id+' '+s.title;
   $('before').disabled=s===shots[0];$('after').disabled=s===shots.at(-1);
   note(k,[s.title,'F'+pads(s.start)+' – F'+pads(s.end-1)+'　共 '+(s.end-s.start)+' 格',s.points.map(([f,t])=>'F'+f+' '+t).join('　·　')]);
 }else{
   const [,a,b,focus]=cuts.find(x=>x[0]===id);
   first=layer?10113:a;last=layer?10167:b-1;
   rail.min=first;rail.max=last;tick(focus);enable(false);
   if(layer){
     note('H12',['三张纸，55 格','口框在左，折角在右上，缺角在右下。','用原始坐标和口型差分重画。撤去任意一张，观察字形的变化。此处省略成片的印刷颗粒。']);
     Layers.loading.then(ok=>{
       if(turn!==token)return;
       if(!ok){err('请完整解压 layers 目录，再打开网页。');return}
       enable(true);tick(focus);
     });
   }else{
     note(id,notes[id]);
     video.onloadedmetadata=()=>{
       if(turn!==token)return;
       if(Math.abs(video.duration-(b-a)/60)>.009){err('片段长度与镜表不符。');return}
       video.currentTime=(focus-a+.5)/60;
       enable(true);tick(focus);
     };
     video.onerror=()=>{if(mode==='cuts'){enable(false);err('找不到片段，请将 media 和网页一起解压。')}};
     video.poster=id==='H12'?'media/F10150.webp':id==='A1'?'media/F0.webp':'frames/'+id+'.webp';
     video.src='media/'+id+'.mp4';video.load();
   }
 }
 if(location.hash!=='#'+view+'-'+id)location.hash=view+'-'+id;
}
function step(d){
 if(mode==='shots'){
   const dest=shots[shots.indexOf(byId(id))+d];if(dest)select('shots',dest.id);
 }else if(ready)frame(n+d)
}
function fromHash(){
 const [v,k]=location.hash.slice(1).split('-');
 const valid=v==='layers'?k==='H12':v==='cuts'?cuts.some(x=>x[0]===k):v==='shots'&&byId(k);
 if(!valid){select('cuts','H12');return}
 if(v!==mode||k!==id)select(v,k);
}
for (const s of 'ABCDEFGHIJ'){
 const b=document.createElement('button');b.textContent=s;b.onclick=()=>select('shots',s+'1');$('letters').append(b)
}
$('cutsTab').onclick=()=>select('cuts',cuts.some(c=>c[0]===id)?id:'H12');
$('shotsTab').onclick=()=>select('shots',id);
$('layersTab').onclick=()=>select('layers','H12');
$('return').onclick=()=>select('cuts','H12');
$('all').onclick=()=>{toggles.forEach(t=>t.checked=true);tick(n)};
toggles.forEach(t=>t.onchange=()=>tick(n));
$('jump').onsubmit=e=>{
 e.preventDefault();
 const target=$('needle').value.trim().toUpperCase();
 if(!byId(target)){
  $('warning').hidden=false;$('warning').textContent='没有这个镜号。可输入 C5、H12 或 J9。';return;
 }
 select(cuts.some(c=>c[0]===target)?'cuts':'shots',target);
 if(innerWidth<941){$('needle').blur();$('picture').scrollIntoView({block:'start'})}
};
$('time').onclick=()=>{clock=!clock;tick(n)};
$('before').onclick=$('prev').onclick=()=>step(-1);
$('after').onclick=$('next').onclick=()=>step(1);
$('play').onclick=$('surface').onclick=play;
$('expand').hidden=!document.fullscreenEnabled;
$('expand').onclick=async()=>{
 try{if(document.fullscreenElement)await document.exitFullscreen();else await $('picture').requestFullscreen()}
 catch(e){err('当前浏览器不支持全屏，可用浏览器的缩放功能。')}
};
rail.oninput=()=>frame(+rail.value);
video.onended=()=>{if(mode==='cuts'){tick(last);paused()}};
addEventListener('keydown',e=>{
 if((e.target.matches('input,textarea')&&e.target!==rail)||e.ctrlKey||e.metaKey||e.altKey)return;
 if(e.code==='ArrowLeft'||e.code==='ArrowRight'){e.preventDefault();step(e.code==='ArrowLeft'?-1:1)}
 if(e.code==='Space'&&mode!=='shots'&&!e.target.matches('a,button:focus-visible:not(#prev,#next,#play)')){e.preventDefault();play()}
 if(e.code==='KeyF'&&mode!=='shots'&&!$('expand').hidden)$('expand').click()
});
window.addEventListener('hashchange',fromHash);
fromHash();
