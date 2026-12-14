'use strict';
const icons={
 fan:[76,52,'<path fill="currentColor" d="M1 26Q4 20 10.2 14L27 31.8L22.5 36.6ZM11.6 12.7Q16.5 7.6 23.1 5.4L31.8 28.5L28 31ZM24.8 4.6Q31 2.1 37.1 2L37.2 27L33.5 28ZM38.9 2Q46 2 51 4.6L42.8 28L39 27ZM52.9 5.4Q60.1 7.8 64.5 12.7L48 31L44.3 28.5ZM65.7 14Q71.3 20 75 26L53.5 36.6L49 31.9Z"/><path d="M21 35L38 44L55 35M26 29L38 44L31 25M38 25V44L45.5 25M50 29L38 44" fill="none" stroke="currentColor" stroke-width="2.6"/><path fill="currentColor" d="M31 45L38 40L45 45L38 50Z"/>'],
 play:[40,40,'<path d="M14.8 12L29 20L14.8 28Z"/>'],
 pause:[40,40,'<path d="M13.7 12H18V28H13.7ZM22.2 12H26.5V28H22.2Z"/>'],
 replay:[40,40,'<path d="M13.5 16A8 8 0 1 1 12.4 22" fill="none" stroke="currentColor" stroke-width="2.7"/><path d="M10.3 11.5V19H18Z"/>'],
 back:[44,34,'<path d="M2 2H6V32H2ZM7 17L26 4V15L43 4V30L26 19V30Z"/>'],
 next:[44,34,'<path d="M1 4L18 15V4L37 17L18 30V19L1 30ZM38 2H42V32H38Z"/>'],
 expand:[40,40,'<path d="M0 0H12V4H4V12H0ZM40 0V12H36V4H28V0ZM40 40H28V36H36V28H40ZM0 40V28H4V36H12V40Z"/>'],
 collapse:[40,40,'<path d="M12 0V12H0V8H8V0ZM28 0H32V8H40V12H28ZM40 28V32H32V40H28V28ZM12 40H8V32H0V28H12Z"/>'],
 jump:[36,36,'<path d="M4 32L31 5M8 5H31V28" stroke="currentColor" stroke-width="3.8" fill="none"/>'],
};
function svg(name){
 const [w,h,paths]=icons[name];
 return '<svg viewBox="0 0 '+w+' '+h+'" fill="currentColor" aria-hidden="true" focusable="false">'+paths+'</svg>';
}
function setIcon(node,name,label,key=''){
 if(!node.querySelector('svg')||node.dataset.svg!==name){
  node.innerHTML=svg(name);node.dataset.svg=name;
 }
 if(label){node.setAttribute('aria-label',label);node.title=label+(key?' · '+key:'')}
}
Array.from(document.querySelectorAll('[data-svg]')).forEach(node=>setIcon(node,node.dataset.svg));
