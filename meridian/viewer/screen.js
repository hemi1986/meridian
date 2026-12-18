'use strict';
const $=id=>document.getElementById(id);
const db=JSON.parse($('data').textContent);
const video=$('film'), seek=$('seek'), player=$('player');
let page, format, sceneIndex, active, previous=0, selected=-1, frame=-1, generation=0, pendingSeek=null;
let startAfterSeek=false, idleTimer, drag=false, volumeOn=true, tick=0;
const stages={HOLD:'Warten',WAIT:'Warten',APPROACH:'Anflug',ALIGN:'Ausrichten',FINAL:'Endanflug',CONTACT:'Kontakt',CAPTURE:'Greifer schließen',LOCKED:'Verriegelt'};
const pad=(n,k=2)=>String(n).padStart(k,'0');
const tc=n=>[Math.floor(n/page.fps/60),Math.floor(n/page.fps)%60,n%page.fps].map(x=>pad(x)).join(':');
const num=(n,d=1)=>Number(n).toFixed(d).replace('.',',');
const distance=n=>n===0?'0 m':n<.01?num(n*1000,1)+' mm':n<1?num(n*100,1)+' cm':num(n,n<10?2:1)+' m';
const setIcon=(id,name)=>$(id).querySelector('use').setAttribute('href','#i-'+name);
const node=(tag,parent,cls,value)=>{
  const el=document.createElement(tag);
  if(cls)el.className=cls;
  if(value!==undefined)el.textContent=value;
  parent.append(el);
  return el;
};
function option(parent,text,fn){
  const btn=node('button',parent,'',text);
  btn.type='button';
  btn.addEventListener('click',fn);
  return btn;
}
function selectedAt(node,index){
  [...node.children].forEach((el,i)=>el.setAttribute('aria-pressed',String(i===index)));
}
function paint(i,force=false){
  if(!page)return;
  i=Math.max(0,Math.min(page.frames-1,Math.floor(i)));
  if(i===frame&&!force)return;
  frame=i;
  seek.value=i;
  const ratio=(100*i/(page.frames-1))+'%';
  $('progress').style.width=ratio;
  $('thumb').style.left=ratio;
  $('time').textContent=tc(i);
  $('index').textContent='F '+pad(i,4);
  seek.setAttribute('aria-valuetext',tc(i));
  const cut=page.shots.findIndex(s=>s.a<=i&&i<s.b);
  if(cut!==selected||force){
    selected=cut;
    const s=page.shots[cut];
    $('shot-title').textContent=s.title;
    $('shot-note').textContent=format.notes?.[cut]||s.note;
    $('shot-index').textContent='Shot '+pad(cut+1)+' / '+pad(page.shots.length);
    $('clip').href=format.clips?.[cut]||s.file;
    $('clip').title=s.name+' · '+(s.b-s.a)+' Bilder · '+format.size.join(' × ')+' ohne Ton';
    [...$('shots').children].forEach((btn,n)=>btn.setAttribute('aria-current',String(n===selected)));
    if($('shots').scrollWidth>$('shots').clientWidth){
      const child=$('shots').children[cut];
      $('shots').scrollLeft=Math.max(0,child.offsetLeft-$('shots').offsetLeft-16);
    }
  }
  const lens=page.optics[format.track||(format.portrait?'vertical':'wide')][i];
  $('fov').textContent=num(lens[0])+'°';
  $('focus').textContent=distance(lens[1]);
  $('aperture').textContent=lens[2]?num(lens[2])+' mm':'Lochblende';
  page.docks.forEach((dock,n)=>{
    const port=$('ports').children[n];
    const [phase,gap,grip]=dock.values[i];
    port.dataset.state=phase;
    const final=phase==='LOCKED',captured=i>=dock.contact;
    const progress=captured?grip:Math.min(100,Math.max(0,100-100*gap/Math.max(.001,dock.values[0][1])));
    port.querySelector('.meter span').style.width=progress+'%';
    port.querySelector('small').textContent=stages[phase]||phase;
    const button=port.querySelector('button');
    button.textContent=captured?(final?'100 %':grip+' %'):distance(gap);
    button.title='Springe zu '+(captured&&!final?'Verriegelung '+tc(dock.locked):'Kontakt '+tc(dock.contact));
  });
}
function clock(){
  if(!video.paused&&!video.seeking&&!drag&&pendingSeek===null&&video.readyState>=2)
    paint(Math.floor((video.currentTime-format.start)*page.fps+.0001));
  if(!video.paused)tick=requestAnimationFrame(clock);
}
function idle(){
  player.classList.remove('idle');
  clearTimeout(idleTimer);
  if(!video.paused)idleTimer=setTimeout(()=>{if(!video.paused)player.classList.add('idle')},2300);
}
function aim(i,pause=true){
  if(pause){
    startAfterSeek=false;
    video.pause();
  }
  const k=Math.min(page.frames-1,Math.max(0,Math.round(i)));
  paint(k);
  if(video.readyState<1){pendingSeek=k;return}
  pendingSeek=null;
  video.currentTime=format.start+(k+.15)/page.fps;
}
function play(){
  const mine=generation;
  if(video.ended||frame===page.frames-1)aim(0,false);
  video.play().catch(err=>{
    if(err.name==='AbortError'||mine!==generation)return;
    $('error').textContent='Wiedergabe nicht verfügbar. Öffne den Film über „Film speichern“.';
    $('error').hidden=false;
  });
}
function toggle(){
  if(startAfterSeek&&video.paused){startAfterSeek=false;return}
  if(video.paused)play();else video.pause();
}
function sound(){
  video.muted=!format.audio||!volumeOn;
  $('sound').disabled=!format.audio;
  $('sound').title=format.audio?'Ton umschalten (M)':'Stummer Clip';
  setIcon('sound',video.muted?'mute':'audio');
  $('sound').setAttribute('aria-pressed',String(!video.muted));
}
function changeFormat(n,keep=true){
  const keepPlaying=keep&&(startAfterSeek||!video.paused);
  const here=keep?frame:0;
  generation++;
  video.pause();
  previous=keep?active:Math.min(1,page.formats.length-1);
  active=n;
  format=page.formats[n];
  $('shots').classList.toggle('portrait-shots',format.portrait);
  if(format.track){
    [...$('shots').querySelectorAll('img')].forEach((pic,k)=>pic.src=page.previews[format.track][k]);
  }
  player.classList.toggle('portrait',format.portrait);
  selectedAt($('versions'),n);
  $('error').hidden=true;
  $('download').href=format.src;
  const size=format.size.join(' × ');
  $('tech').textContent=size+'   /   '+page.fps+' fps   /   '+page.frames+' Bilder';
  $('stats').textContent='Bildquelle '+size+' · '+format.samples+' Samples pro Bildpunkt · '+format.rays+' Lichtpfade pro Vertex · GI '+format.gi+' · '+format.key+'.';
  $('files').replaceChildren();
  for(const [text,href] of Object.entries({...page.links,...db.links})){
    const a=node('a',$('files'),null,text);
    a.href=href;
    if(/\.(zip|mp4|wav|exr)$/i.test(href))a.download='';
    else{a.target='_blank';a.rel='noopener'}
  }
  sound();
  pendingSeek=here;
  startAfterSeek=keepPlaying;
  video.src=format.src;
  video.load();
  video.playbackRate=Number($('speed').value);
  paint(here,true);
}
function changeFilm(idx){
  if(sceneIndex===idx)return;
  sceneIndex=idx;
  page=db.films[idx];
  document.title=page.label+' · Meridian Studio';
  $('heading').textContent=page.label;
  $('subtitle').textContent=page.title;
  $('note').textContent=page.note;
  $('end').textContent=tc(page.frames);
  selectedAt($('programmes'),idx);
  $('versions').replaceChildren();
  $('ports').replaceChildren();
  $('ports').hidden=page.docks.length===0;
  $('shots').replaceChildren();
  $('points').replaceChildren();
  $('shots').style.setProperty('--count',Math.min(page.shots.length,6));
  seek.max=page.frames-1;
  page.formats.forEach((v,n)=>option($('versions'),v.label,()=>{if(n!==active)changeFormat(n)}));
  page.docks.forEach(d=>{
    const port=node('div',$('ports'),'port');
    const row=node('div',port,'pair');
    node('b',row,null,d.code);
    node('strong',row,null,d.name);
    const btn=option(row,'',()=>aim(frame>=d.contact&&frame<d.locked?d.locked:d.contact));
    btn.className='jump';
    btn.setAttribute('aria-label',d.name+' am Anschluss '+d.code+' zeigen');
    node('span',node('div',port,'meter'));
    node('small',port);
  });
  page.shots.forEach((s,n)=>{
    const btn=option($('shots'),'',()=>aim(s.a));
    btn.title=tc(s.a)+' · '+s.title;
    const cell=node('span',btn,'img'), pic=node('img',cell);
    if(s.poster)pic.src=s.poster;pic.alt='';
    node('span',cell,'duration',num((s.b-s.a)/page.fps,1)+' s');
    const caption=node('span',btn,'caption');
    node('b',caption,null,pad(n+1));
    node('span',caption,null,s.title);
    if(n){const k=node('i',$('points'));k.style.left=(100*s.a/(page.frames-1))+'%'}
  });
  changeFormat(0,false);
}

function full(){
  const p=document.fullscreenElement?document.exitFullscreen():player.requestFullscreen();
  if(p)p.catch(()=>{if(video.webkitEnterFullscreen)video.webkitEnterFullscreen()});
}
video.addEventListener('loadedmetadata',()=>{
  if(pendingSeek!==null)aim(pendingSeek,false);
  video.playbackRate=Number($('speed').value);
  if(startAfterSeek){startAfterSeek=false;play()}
});
video.addEventListener('error',()=>{
  $('error').textContent='Der Film fehlt oder der Browser unterstützt den Codec nicht. Entpacke die Dateien zusammen und probiere die HD-Fassung.';
  $('error').hidden=false;
});
video.addEventListener('play',()=>{
  setIcon('toggle','pause');
  $('toggle').setAttribute('aria-label','Pause');
  cancelAnimationFrame(tick);
  tick=requestAnimationFrame(clock);
  idle();
});
video.addEventListener('pause',()=>{
  setIcon('toggle','play');
  $('toggle').setAttribute('aria-label','Start');
  cancelAnimationFrame(tick);
  idle();
});
video.addEventListener('ended',()=>paint(page.frames-1));
video.addEventListener('seeked',()=>{
  if(!drag&&pendingSeek===null&&!video.seeking)paint((video.currentTime-format.start)*page.fps+.0001);
});
$('box').onclick=toggle;
$('toggle').onclick=toggle;
$('prev').onclick=()=>aim(frame-1);
$('next').onclick=()=>aim(frame+1);
$('speed').onchange=()=>video.playbackRate=Number($('speed').value);
$('sound').onclick=()=>{volumeOn=!volumeOn;sound()};
$('full').onclick=full;
$('repeat').onclick=()=>{video.loop=!video.loop;$('repeat').setAttribute('aria-pressed',String(video.loop))};
player.addEventListener('pointermove',idle);
player.addEventListener('focusin',idle);
seek.addEventListener('pointerdown',()=>drag=true);
window.addEventListener('pointerup',()=>drag=false);
window.addEventListener('pointercancel',()=>drag=false);
seek.addEventListener('input',()=>aim(Number(seek.value)));
seek.addEventListener('pointermove',e=>{
  const box=seek.getBoundingClientRect();
  const x=Math.min(box.width,Math.max(0,e.clientX-box.left));
  $('hover').hidden=false;
  $('hover').style.left=Math.min(box.width-41,Math.max(x,41))+'px';
  $('hover').textContent=tc(Math.round(x/box.width*(page.frames-1)));
});
seek.addEventListener('pointerleave',()=>$('hover').hidden=true);
document.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||e.target.tagName==='SELECT')return;
  if(e.key===' '&&e.target.matches('summary:focus-visible'))return;
  switch(e.key.toLowerCase()){
    case ' ':toggle();break;
    case 'arrowright':aim(frame+(e.shiftKey?page.fps:1));break;
    case 'arrowleft':aim(frame-(e.shiftKey?page.fps:1));break;
    case 'home':aim(0);break;
    case 'end':aim(page.frames-1);break;
    case 'f':full();break;
    case 'm':$('sound').click();break;
    case 'v':if(previous!==active)changeFormat(previous);break;
    default:
      if(!/^[1-9]$/.test(e.key)||Number(e.key)>page.shots.length)return;
      aim(page.shots[Number(e.key)-1].a);
  }
  e.preventDefault();
  idle();
});
db.films.forEach((v,n)=>option($('programmes'),v.label,()=>changeFilm(n)));
changeFilm(0);
