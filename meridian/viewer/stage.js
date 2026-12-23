'use strict';
const {plan,geometry}=JSON.parse(document.getElementById('data').textContent);
const $=q=>document.querySelector(q);
const {shots,sets,fps,frames}=plan;
const pad=n=>String(n).padStart(2,'0');
const number=(n,d=1)=>n.toLocaleString('de-DE',{minimumFractionDigits:d,maximumFractionDigits:d});
const time=f=>[Math.floor(f/fps/60),Math.floor(f/fps)%60,f%fps].map(pad).join(':');
const map=$('#map'), seek=$('#seek');
const svgNS='http://www.w3.org/2000/svg';
let index=-1,frame=0,format='16x9',close=false,framing=false,playhead=null;
const kinds={steam:'Dampf',smoke:'Rauch',dust:'Staub',sparks:'Funken'};
function el(tag,props={},text,parent=map){
  const node=document.createElementNS(svgNS,tag);
  for(const [k,v] of Object.entries(props))node.setAttribute(k,v);
  if(text!==undefined)node.textContent=text;
  parent.append(node);
  return node;
}
function make(tag,parent,text){
  const item=document.createElement(tag);
  if(text!==undefined)item.textContent=text;
  parent.append(item);
  return item;
}
function sample(path,local){
  const i=path.findIndex(p=>p[0]>=local);
  if(i<=0)return path[0];
  const a=path[i-1],b=path[i],t=(local-a[0])/(b[0]-a[0]);
  return a.map((v,k)=>v+(b[k]-v)*t);
}
function field(shot,geo,info,lens,local,w,h){
  const aspect=format==='16x9'?16/9:9/16;
  const H=Math.min(h-34,(w-32)/aspect), W=H*aspect, left=(w-W)*.5,top=(h-H)*.5;
  const [,x,y,z,ax,ay,az,fov,rx,ry,rz,ux,uy,uz]=lens;
  const d=Math.hypot(ax-x,ay-y,az-z);
  const A=(ax-x)/d,B=(ay-y)/d,C=(az-z)/d;
  const focal=H*.5/Math.tan(fov*Math.PI/360);
  function project(p,q,r){
    p-=x;q-=y;r-=z;
    const depth=A*p+B*q+C*r;
    if(depth<.008)return null;
    const scale=focal/depth;
    return [w/2+(rx*p+ry*q+rz*r)*scale,h/2-(ux*p+uy*q+uz*r)*scale,scale];
  }
  map.setAttribute('viewBox','0 0 '+w+' '+h);
  map.replaceChildren();
  const clip=el('clipPath',{id:'crop'},undefined,el('defs'));
  const rect={x:left,y:top,width:W,height:H};
  el('rect',rect,undefined,clip);
  el('rect',{...rect,fill:'#0c151c',stroke:'#60767c'});
  const stage=el('g',{'clip-path':'url(#crop)'});
  for(const t of [1/3,2/3]){
    el('line',{x1:left+W*t,x2:left+W*t,y1:top,y2:top+H,stroke:'#24343d'},undefined,stage);
    el('line',{y1:top+H*t,y2:top+H*t,x1:left,x2:left+W,stroke:'#24343d'},undefined,stage);
  }
  const portrait=format==='9x16',goals=portrait&&shot.portrait_must_see||shot.must_see;
  const margin=portrait&&shot.portrait_safe_margin||shot.safe_margin;
  if(goals.length)el('rect',{x:left+margin*W,y:top+margin*H,width:W*(1-2*margin),height:H*(1-2*margin),fill:'none',stroke:'#39564e','stroke-dasharray':'4 5'},undefined,stage);
  const state=sample(info.motion,local);
  const track=new Set(goals.map(k=>k.split(':')[0]));
  const moving=new Set(shot.actions.map(k=>k.object));
  for(const [k,name] of info.members.entries()){
    const shape=geo.geometry[name], positions=[], a=shape.points, ids=shape.lines, m=1+12*k;
    const coord=(o,i)=>state[o]*a[i]+state[o+1]*a[i+1]+state[o+2]*a[i+2]+state[o+3];
    for(let i=0;i<a.length;i+=3)positions.push(project(coord(m,i),coord(m+4,i),coord(m+8,i)));
    let path='';
    for(let i=0;i<ids.length;i+=2){
      const p=positions[ids[i]],q=positions[ids[i+1]];
      if(!p||!q||Math.max(p[0],q[0])<left||Math.min(p[0],q[0])>left+W||Math.max(p[1],q[1])<top||Math.min(p[1],q[1])>top+H)continue;
      path+='M'+p[0].toFixed(1)+' '+p[1].toFixed(1)+'L'+q[0].toFixed(1)+' '+q[1].toFixed(1);
    }
    const hot=moving.has(name),active=hot||k===0||track.has(name);
    const node=el('path',{d:path,stroke:hot?'#ffbf6d':active?'#e4b678':'#809aa4',opacity:hot?.94:active?.57:.45,'stroke-width':hot?1.1:.84,fill:'none'},undefined,stage);
    el('title',{},name+(shape.proxy?' · Raumgrenze':''),node);
    for(const [id,char] of shape.letters||[]){
      const p=positions[id],q=positions[id+1],r=positions[id+2];
      if(!p||!q||!r)continue;
      const size=Math.hypot(r[0]-p[0],r[1]-p[1])*1.75;
      if(size<5||p[0]-size<left||p[0]+size>left+W||p[1]-size<top||p[1]+size>top+H)continue;
      const angle=Math.atan2(q[1]-p[1],q[0]-p[0])*180/Math.PI;
      const letter=el('text',{x:p[0],y:p[1],'text-anchor':'middle','dominant-baseline':'central',transform:'rotate('+angle+' '+p[0]+' '+p[1]+')'},char,stage);
      letter.style.fontSize=size+'px';
      letter.style.fill=active?'#e7c495':'#a3b8c2';
    }
  }
  const j=info.motion.findIndex(p=>p[0]>=local);
  const emitted=info.media[j<0?info.media.length-1:j];
  let live=0;
  for(const [i,row] of emitted.entries()){
    live+=row[0];
    const kind=info.sources[i].kind, color=kind==='sparks'?'#ff955b':'#9fddff';
    for(let a=4;a<row.length;a+=4){
      const s=project(row[a],row[a+1],row[a+2]);
      if(!s)continue;
      const radius=Math.max(1.3,s[2]*row[a+3]);
      el('circle',{cx:s[0],cy:s[1],r:radius,stroke:color,'stroke-opacity':.43,fill:color,'fill-opacity':radius>3?.07:.58},undefined,stage);
    }
    if(row[0]){
      const origin=project(row[1],row[2],row[3]);
      if(origin)el('circle',{cx:origin[0],cy:origin[1],r:3,fill:color},undefined,stage);
    }
  }
  for(const [i,id] of goals.entries()){
    const o=1+12*info.members.length+3*i;
    const pt=project(...state.slice(o,o+3));
    if(!pt)continue;
    const [u,v]=pt;
    el('circle',{cx:u,cy:v,r:6,fill:'#0c2729',stroke:'#8ff3dc','stroke-width':1.5},undefined,stage);
    el('circle',{cx:u,cy:v,r:2,fill:'#9cf4df'},undefined,stage);
    let word=id.split(':').pop();
    const aliases={tip:'Zeiger',handle:'Griff',vent:'Ventil',lens:'Leuchte',contact:'Kontakt'};
    word=aliases[word]||word;
    if(word.length>15)word=word.slice(0,14)+'…';
    const dx=u<w/2?11:-11,ty=v<top+32?v+18:v-14;
    if(word.length*8+23<W*.5)el('text',{x:u+dx,y:ty,class:'cyan','text-anchor':dx<0?'end':'start',stroke:'#0b141a','stroke-width':4,'paint-order':'stroke'},word,stage);
  }
  if(lens.length>=17){
    const pin=project(...lens.slice(14,17));
    if(pin){
      const [cx,cy]=pin;
      el('circle',{cx,cy,r:8,stroke:'#ffca8a','stroke-width':1.7,fill:'none',class:'aim'},undefined,stage);
      el('circle',{cx,cy,r:2.4,fill:'#ffca8a',stroke:'#342511'},undefined,stage);
    }
  }
  const a=Object.values(shot.lenses[format].landmarks||{});
  $('#scale').textContent=(live?live+' Partikel · ':'')+(a.length?'Rand ≥ '+Math.floor(Math.min(...a.map(v=>v.margin))*100)+' %':format);
}
const draw=()=>{
  const shot=shots[index], venue=sets[shot.world], geo=geometry[shot.world];
  const path=geo.paths[shot.shot][format];
  const local=frame-shot.film[0], lens=sample(path,local), [,x,y,z,ax,ay,az,fov]=lens;
  const distance=Math.hypot(ax-x,ay-y,az-z);
  $('#height').textContent=number(y,2)+' m';
  $('#distance').textContent=number(distance,2)+' m';
  $('#fov').textContent=number(fov)+'°';
  const w=Math.max(200,map.clientWidth),h=Math.max(200,map.clientHeight);
  $('#subjectKey').textContent=framing?'Motivkanten':'Motiv';
  $('#cameraKey').textContent=framing?'Prüfpunkt':'Kamera';
  $('#aisles').hidden=framing||!venue.floor?.keep_clear?.length;
  $('#zoom').hidden=framing;
  if(framing)return field(shot,geo,geo.paths[shot.shot],lens,local,w,h);
  const mobile=w<492;
  const [width,depth]=venue.floor?.size||[0,0];
  // A convex hull around a yard, a roof or scenery can hide a whole set.
  // Paint large outlines underneath small details, even above ground level.
  const area=pts=>Math.abs(pts.reduce((s,[x,z],i)=>{
    const [u,v]=pts[(i+1)%pts.length];
    return s+x*v-z*u;
  },0))*.5;
  const items=Object.entries(geo.objects).map(([k,item])=>[k,item,area(item.xz)]);
  items.sort((a,b)=>b[2]-a[2]||a[1].y-b[1].y);
  const box=path.flatMap(row=>[[row[1],row[3]],[row[4],row[6]]]);
  const outline=marked&&geo.objects[marked]?.xz;
  if(outline)box.push(...outline);
  if(close){
    const pad=Math.max(0.13,distance*.37);
    box.push([ax-pad,az-pad],[ax+pad,az+pad]);
  }else if(venue.floor){
    box.push([-width/2,-depth/2],[width/2,depth/2]);
  }else for(const [,item] of items)box.push(...item.xz);
  const limits=k=>[Math.min(...box.map(p=>p[k])),Math.max(...box.map(p=>p[k]))];
  const [x0,x1]=limits(0),[z0,z1]=limits(1);
  const scale=Math.min((w-(mobile?48:114))/Math.max(x1-x0,.01),(h-54)/Math.max(z1-z0,.01));
  const X=u=>w/2+scale*(u-(x1+x0)/2), Z=v=>h/2+scale*(v-(z1+z0)/2);
  const point=([u,v])=>[X(u),Z(v)].join(',');
  const px=(a,b,c,d)=>({x:X(a),y:Z(b),width:(c-a)*scale,height:(d-b)*scale});
  const rect=(a,b,c,d,props)=>el('rect',{...px(a,b,c,d),...props});
  const line=(a,b,c,d,props)=>el('line',{x1:a,y1:b,x2:c,y2:d,...props});
  map.setAttribute('viewBox','0 0 '+w+' '+h);
  map.replaceChildren();
  const defs=el('defs');
  const hash=el('pattern',{id:'hatch',width:8,height:8,patternUnits:'userSpaceOnUse',patternTransform:'rotate(34)'},undefined,defs);
  el('path',{d:'M0 0V8',stroke:'#607b85','stroke-opacity':.45,'stroke-width':2},undefined,hash);
  if(venue.floor){
    rect(-width/2,-depth/2,width/2,depth/2,{fill:'#15242c',stroke:'#708590','stroke-width':2,rx:1});
  }
  const span=Math.pow(10,Math.floor(Math.log10(34/scale)));
  const interval=[1,2,5,10].map(n=>n*span).find(v=>v*scale>=20);
  const [l,rgt,t,b]=close?[x0-w/scale,x1+w/scale,z0-h/scale,z1+h/scale]:[x0,x1,z0,z1];
  function grid(start,end,paint){
    const first=Math.ceil(start/interval),last=Math.floor(end/interval);
    for(let i=0;i<Math.min(last-first+1,1024);i++)paint((first+i)*interval);
  }
  grid(l,rgt,x=>line(X(x),Z(t),X(x),Z(b),{stroke:'#344750',opacity:.5}));
  grid(t,b,z=>line(X(l),Z(z),X(rgt),Z(z),{stroke:'#344750',opacity:.5}));
  $('#scale').textContent='Raster '+number(interval,Math.max(0,-Math.floor(Math.log10(interval))))+' m';
  for(const r of venue.floor?.keep_clear||[])rect(...r,{fill:'url(#hatch)',stroke:'#66828c','stroke-dasharray':'5 5'});
  if(venue.floor&&!close){
    el('text',{x:X(0),y:Z(-depth/2)-10,'text-anchor':'middle'},number(width)+' m');
    const pos=(X(-width/2)-11)+' '+Z(0);
    el('text',{x:X(-width/2)-11,y:Z(0),'text-anchor':'middle',transform:'rotate(-90 '+pos+')'},number(depth)+' m');
  }
  const target=shot.target.split(':')[0];
  const group=Object.entries(venue.placements).find(([,v])=>v.members.includes(target));
  const names=new Set(group?.[1].members||[target]);
  for(const [name,item,m2] of items){
    if(venue.floor&&item.asset==='room.works@1')continue;
    const active=names.has(name),tone=active?'#ffc078':'#7f969f';
    const coverage=m2*scale*scale/(w*h);
    const opacity=(active?.81:.70)/(1+coverage*(active?1.2:5.5));
    const node=el('polygon',{points:item.xz.map(point).join(' '),fill:active?'#966b3c':'#344853',stroke:tone,'stroke-width':active?1.4:1,'fill-opacity':opacity});
    el('title',{},name+' · '+item.asset,node);
  }
  const dx=ax-x,dz=az-z,r=Math.hypot(dx,dz),tan=Math.tan(fov*Math.PI/360)*(format==='16x9'?16/9:9/16);
  const arm=distance*tan/Math.max(.0001,r);
  if(r>.001)el('polygon',{points:[[x,z],[ax+dz*arm,az-dx*arm],[ax-dz*arm,az+dx*arm]].map(point).join(' '),fill:'#70d1bd','fill-opacity':.15,stroke:'#91dac8','stroke-opacity':.6});
  line(X(x),Z(z),X(ax),Z(az),{stroke:'#aaf3e3','stroke-dasharray':'5 4'});
  const mint='#96f2dc',gold='#ffd099';
  el('polyline',{points:path.map(v=>point([v[1],v[3]])).join(' '),stroke:mint,'stroke-width':3,fill:'none','stroke-linecap':'round'});
  for(const row of [path[0],path[path.length-1]])el('circle',{cx:X(row[1]),cy:Z(row[3]),r:3,fill:mint});
  el('circle',{cx:X(ax),cy:Z(az),r:8,stroke:gold,'stroke-width':1.5,fill:'none'});
  el('circle',{cx:X(ax),cy:Z(az),r:2.5,fill:gold});
  const theta=Math.atan2(dz,dx)*180/Math.PI;
  el('path',{d:'M-8 -7 L-8 7 L10 0 Z',transform:'translate('+X(x)+' '+Z(z)+') rotate('+theta+')',fill:mint,stroke:'#0b2f2c','stroke-width':1.6});
  function tag(x,y,label,cls,tone,right,shift=0){
    const l=label.length*7+17, end=Math.max(l+6,Math.min(w-6,x+(right?l+22:-22)));
    const u=end-l, v=Math.min(h-15,Math.max(15,y+shift));
    line(x,y,right?u:end,v,{stroke:tone});
    el('rect',{x:u,y:v-12,width:l,height:24,rx:5,stroke:tone,'stroke-opacity':.5,fill:'#0e1a20'});
    el('text',{x:u+8,y:v+4,class:cls},label);
  }
  if(outline){
    const center=k=>outline.reduce((u,p)=>u+p[k],0)/outline.length;
    const u=X(center(0)),v=Z(center(1));
    const highlight=el('polygon',{points:outline.map(point).join(' '),fill:'#c8b3ff','fill-opacity':.26,stroke:'#d2baff','stroke-width':2,id:'picked'});
    el('title',{},marked+' · Grundriss am Anfang',highlight);
    el('circle',{cx:u,cy:v,r:14,fill:'none',stroke:'#d2baff','stroke-width':2});
    const label=marked.length<=22?marked:marked.slice(0,19)+'…';
    const rows=[-38,38,-74,74].filter(a=>v+a>=15&&v+a<=h-15);
    const shift=rows.find(a=>Math.abs(v+a-Z(az))>27&&Math.abs(v+a-Z(z))>27)??rows[0];
    tag(u,v,label,'violet','#d2baff',u<w/2,shift);
  }
  const label=shot.target.length<=22?shot.target:shot.target.slice(0,19)+'…';
  tag(X(ax),Z(az),label,'active',gold,X(ax)<w*.5);
  if(!mobile||Math.hypot(dx,dz)*scale>48)tag(X(x),Z(z),'CAM '+pad(index+1),'cyan',mint,X(x)<w*.5&&(Math.abs(Z(z)-Z(az))>28||X(ax)>w*.5));
};

const workshop=$('#workshop'),part=$('#part'),locate=$('#locate');
let marked='',inspecting=null;

function explain(){
  marked='';
  const choice=part.value;
  locate.disabled=!Object.hasOwn(geometry[shots[index].world].objects,choice);
  locate.textContent='Im Grundriss zeigen';
  const info=inspecting.parts[choice];
  $('#stock').replaceChildren();$('#result').replaceChildren();
  $('#changes').textContent='';
  if(!info)return;
  for(const [block,title,recipe,triangles,metric] of [
      [$('#stock'),'Vorher',info.source,info.before,info.stock],
      [$('#result'),'Nachher',info.asset||info.source,info.after,info.result]]){
    make('strong',block,title+' · '+recipe);
    const size=metric.upper_m.map((v,k)=>number((v-metric.lower_m[k])*1000,2));
    make('span',block,number(triangles,0)+' Dreiecke · '+size.join(' × ')+' mm');
    const slots=Object.keys(metric.finish_slots).sort();
    make('code',block,slots.length?slots.join(' · '):'Keine belegbaren Flächen');
  }
  const changes=[];
  if(info.asset)changes.push('Rezeptwechsel mit eigenen Materialien');
  if(info.edge_mm)changes.push('Kantenradius bis '+number(info.edge_mm,2)+' mm');
  for(const [a,b] of Object.entries(info.finish_map||{}))changes.push(a+' → '+b);
  $('#changes').textContent=changes.join(' · ');
}

function details(shot,venue){
  const info=venue.detail;
  marked='';
  workshop.hidden=!info;
  if(!info){inspecting=null;return}
  const keys=Object.keys(info.parts);
  if(inspecting!==info){
    inspecting=info;
    const entries=Object.entries(info.parts);
    const gain=entries.reduce((n,[,v])=>n+v.after-v.before,0);
    const text='Formteile und Materialien · '+keys.length+' von '+venue.objects+' Teilen bearbeitet';
    $('#detailSummary').textContent=text+' · '+number(venue.triangles-gain,0)+' → '+number(venue.triangles,0)+' Dreiecke';
    const moved=Object.entries(info.translation_m||{});
    $('#reposition').textContent=info.translation_m===null
      ? 'Neue Anordnung ohne Vergleich. '+info.source_layout_error
      : moved.length?'Verschiebung in lokalen Millimetern · '+moved.map(([name,delta])=>name+' ['+delta.map(x=>number(x*1000,2)).join(' / ')+']').join(' · ')
      :'Alle lokalen Objektursprünge blieben an ihren Positionen.';
    part.replaceChildren();
    $('.detail-picker').hidden=!entries.length;
    $('#parts').hidden=!entries.length;
    $('#workshop .fineprint').hidden=!entries.length;
    entries.sort((a,b)=>(b[1].after-b[1].before)-(a[1].after-a[1].before));
    for(const [id,v] of entries)make('option',part,id+' · '+(v.asset||v.source)).value=id;
  }
  const subject=shot.target.split(':')[0];
  if(keys.includes(subject))part.value=subject;
  explain();
}
part.onchange=()=>{explain();draw()};
locate.onclick=()=>{
  pause();
  marked=marked?'':part.value;
  locate.textContent=marked?'Markierung entfernen':'Im Grundriss zeigen';
  if(marked)zoom(true);
  setView(false);
  if(marked)map.scrollIntoView({block:'center'});
};
workshop.ontoggle=()=>{
  if(!workshop.open&&marked){marked='';locate.textContent='Im Grundriss zeigen';draw()}
};

function select(i){
  index=i;
  const shot=shots[i],venue=sets[shot.world], floor=venue.floor;
  details(shot,venue);
  zoom(!!(floor&&shot.must_see.length));
  for(const [j,item] of [...$('nav').children].entries()){
    item.setAttribute('aria-current',String(i===j));
    $('#sections').children[j].setAttribute('aria-current',String(i===j));
  }
  $('#world').textContent=shot.world.split(/[-_]/).join(' ');
  $('#span').textContent=venue.objects+' Teile · '+venue.triangles.toLocaleString('de-DE')+' Dreiecke';
  $('#aisles').hidden=!floor?.keep_clear?.length;
  $('#focus').textContent=pad(i+1)+' / '+shot.target;
  $('h2').textContent=shot.label;
  $('#note').textContent=shot.note;
  const actions=$('#actions');
  actions.replaceChildren();
  for(const action of shot.actions){
    const button=make('button',actions);
    const angles=action.rot.map((r,j)=>r?'XYZ'[j]+' '+number(r,0)+'°':'').filter(Boolean).join(' ');
    const offset=action.pos.some(n=>n)?'Δ '+action.pos.map(v=>number(v,2)).join(' / ')+' m':'';
    make('b',button,action.object+' · '+([angles,offset].filter(Boolean).join(' · ')||'Ruhelage'));
    make('span',button,time(action.film[1])+' ↗');
    button.title='Zum Ende der Bewegung springen';
    button.onclick=()=>jump(action.film[1]);
  }
  const events=$('#events');
  events.replaceChildren();
  for(const event of shot.effects){
    const b=make('button',events);
    make('b',b,kinds[event.kind]+' · '+(event.attach||event.id));
    const midpoint=Math.floor((event.film[0]+event.film[1])/2);
    make('span',b,time(midpoint)+' ↗');
    b.title='Effekt von '+time(event.film[0])+' bis '+time(event.film[1]-1)+' im Bildfeld prüfen';
    b.onclick=()=>{jump(midpoint);setView(true)};
  }
  $('#proof').textContent='Kameraweg in beiden Formaten geprüft.'+(shot.must_see.length?' Sichtprüfung für '+shot.must_see.join(', ')+'.':'');
  const more=shot.portrait_must_see?.slice(shot.must_see.length);
  if(more?.length)$('#proof').textContent+=' Zusätzlich im Hochformat geprüft · '+more.join(', ')+'.';
  if(Object.values(shot.lenses).some(lens=>lens.composition))$('#proof').textContent+=' Der orange Ring zeigt die Bildposition des gewählten Punkts.';
}
function setView(active){
  framing=active;
  $('#planView').setAttribute('aria-pressed',String(!active));
  $('#frameView').setAttribute('aria-pressed',String(active));
  map.setAttribute('aria-label',active?'Schematische Projektion von Motiv und Prüfpunkten':'Grundriss mit Motiv, Aufnahmerichtung und Kameraweg');
  $('#hint').textContent=active?'Schematische Projektion · Kanten auch hinter Flächen · Partikel als Stichprobe · Fremdmodelle als Boxen':'Grundriss am Anfang der Szene · Kamerawege abgetastet · Zeitcode in Minuten, Sekunden und Bildern';
  draw();
}
function pause(){
  if(playhead!==null)cancelAnimationFrame(playhead);
  playhead=null;
  $('#play').textContent='▶';
  $('#play').setAttribute('aria-label','Abspielen');
}
function play(){
  if(playhead!==null){pause();return}
  if(frame===frames-1)jump(0);
  const begin=performance.now(),at=frame;
  $('#play').textContent='Ⅱ';
  $('#play').setAttribute('aria-label','Anhalten');
  function tick(now){
    const next=at+Math.floor(Math.max(now-begin,0)*fps/1000);
    if(next!==frame)jump(next,true);
    if(frame===frames-1)pause();
    else playhead=requestAnimationFrame(tick);
  }
  playhead=requestAnimationFrame(tick);
}
function jump(n,playing=false){
  if(!playing&&playhead!==null)pause();
  frame=Math.max(0,Math.min(frames-1,n));
  const i=shots.findIndex(shot=>frame<shot.film[1]);
  if(i!==index)select(i);
  seek.value=frame;
  $('#tc').value=time(frame);
  $('#count').value=(frame+1)+' / '+frames;
  seek.setAttribute('aria-valuetext','Bild '+(frame+1)+' von '+frames);
  $('#prev').disabled=frame===0;
  $('#next').disabled=frame===frames-1;
  draw();
}
function aspect(wide){
  format=wide?'16x9':'9x16';
  $('#wide').setAttribute('aria-pressed',String(wide));
  $('#tall').setAttribute('aria-pressed',String(!wide));
  draw();
}
document.title=plan.title+' · Meridian';
$('h1').textContent=plan.title;
$('#length').textContent=number(frames/fps,2)+' s';
$('#rate').textContent=fps+' fps';
for(const [i,row] of shots.entries()){
  const b=make('button',$('nav'));
  make('b',b,pad(i+1));
  make('span',b,row.label);
  make('em',b,time(row.film[0]));
  b.onclick=()=>jump(row.film[0]);
  make('div',$('#sections')).style.flex=String(row.film[1]-row.film[0]);
}
seek.max=frames-1;
seek.oninput=()=>jump(seek.valueAsNumber);
$('#wide').onclick=()=>aspect(true);
$('#tall').onclick=()=>aspect(false);
$('#frameView').onclick=()=>setView(true);
$('#planView').onclick=()=>setView(false);
$('#play').onclick=play;
document.addEventListener('visibilitychange',()=>{if(document.hidden)pause()});
function zoom(active){
  close=active;
  $('#zoom').setAttribute('aria-pressed',String(active));
  $('#zoom').textContent=active?'Gesamtraum':'Motiv vergrößern';
}
$('#zoom').onclick=()=>{zoom(!close);draw()};
$('#prev').onclick=()=>jump(frame-1);
$('#next').onclick=()=>jump(frame+1);
document.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||e.target.closest?.('#workshop'))return;
  if(e.key==='ArrowRight'||e.key==='ArrowLeft'){
    e.preventDefault();
    jump(frame+(e.key==='ArrowRight'?1:-1));
  }
  if(e.key.toLowerCase()==='v')aspect(format!=='16x9');
  if(e.key.toLowerCase()==='b')setView(true);
  if(e.key.toLowerCase()==='g')setView(false);
  if(e.code==='Space'){e.preventDefault();if(!e.repeat)play()}
  if(/^[1-9]$/.test(e.key)&&shots[+e.key-1])jump(shots[+e.key-1].film[0]);
});
function openFrame(){
  const view=/^#view-(\d{1,8})-(16x9|9x16)$/.exec(location.hash);
  if(!view||+view[1]>=frames)return false;
  jump(+view[1]);
  aspect(view[2]==='16x9');
  setView(true);
  return true;
}
addEventListener('hashchange',openFrame);
if(!openFrame())jump(0);
new ResizeObserver(draw).observe(map);
