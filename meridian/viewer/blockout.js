"use strict";
const $=name=>document.getElementById(name), doc=JSON.parse($("data").textContent);
const {size:[w,h],eye,camera:C,boxes,controls,pins,geometry:G}=doc;
const add=(a,b)=>a.map((v,i)=>v+b[i]), sub=(a,b)=>a.map((v,i)=>v-b[i]);
const mul=(a,k)=>a.map(v=>v*k), dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0);
const clamp=(v,l,h)=>Math.max(l,Math.min(v,h));
const fmt=(x,k=2)=>Number(x).toFixed(k).replace(".",",");
const text=(name,s)=>{$(name).textContent=s};
function el(p,t,s){const e=document.createElement(t);if(s!=null)e.textContent=s;p.append(e);return e}
function stat(label,value){
 const row=el($("numbers"),"div");row.className="stat";el(row,"dt",label);el(row,"dd",value)
}
const canvas=$("view"), ctx=canvas.getContext("2d",{alpha:true}), ratio=w/h;
const W=canvas.width=clamp(Math.round(1470*Math.min(1,ratio)),1,1830), H=canvas.height=clamp(Math.round(W/ratio),1,1830);
$("screen").style.aspectRatio=String(ratio);$("screen").style.setProperty("--aspect",ratio);
$("study").onerror=()=>{$("missing").hidden=$("study").hidden}; $("study").src=doc.photo;
if(doc.credit)text("credits","Bildstudie · "+doc.credit);
text("overlap",doc.overlaps.length?"Überschneidungen prüfen · "+doc.overlaps.slice(0,6).map(o=>o.a+" / "+o.b).join(" · "):"Keine Überschneidungen der Quader über 1 mm.");
text("origin",doc.source+"  /  "+w+" × "+h+" px");text("size",w+" × "+h);
text("status",doc.ok?"Rohbau · "+boxes.length+" Körper":"Messung prüfen");
if(!doc.ok)$("status").classList.add("bad");
stat("Maßstab",fmt(G.scale.height_m)+" m · "+(doc.assumed?"angenommen":"gemessen"));
stat("Kamerahöhe",fmt(eye[1])+" m");stat("Vertikaler Bildwinkel",fmt(C.fov,1)+"°");
stat("Brennweite im Bild",fmt(C.focal_px,1)+" px");
for(const [id,p] of Object.entries(controls)){
 const row=el($("controls"),"div");row.className="stat";
 el(row,"span",id);el(row,"b",fmt(p.error_px)+" px").className=p.ok?"":"bad"
}
const n=Object.keys(controls).length;
text("caution",doc.issues.length?doc.issues.join(" "):n?"Unabhängige Bildpunkte bei einer Toleranz von "+fmt(G.max_error_px,1)+" px.":"Keine zurückgehaltenen Kontrollpunkte.");
text("scale",doc.assumed?"Die Bezugshöhe ist eine Annahme. Der Maßstab aller daraus abgeleiteten Strecken hängt von ihr ab.":"Der Maßstab folgt der angegebenen Bezugshöhe. Prüfe das Ergebnis mit einer zweiten bekannten Strecke.");
text("edge","Einzelbild mit rechtwinkligen Hauptrichtungen und zentriertem Objektiv. Die Körper sind Platzhalter. Verdeckungen, vorgegebene Breiten und ungemessene Flächen bleiben gestalterische Annahmen.");
for(const [id,p] of Object.entries(pins)){
 const tr=el($("marks"),"tr");el(tr,"td",id);
 for(const x of p)el(tr,"td",fmt(x,3));
 const rate=doc.plane_m_per_px[id];el(tr,"td",rate===undefined?"—":fmt(rate,3))
}
const faces=[[0,1,3,2],[4,6,7,5],[0,2,6,4],[1,5,7,3],[0,4,5,1],[2,3,7,6]];
const edges=Array.from({length:8},(_,i)=>[1,2,4].filter(k=>!(k&i)).map(k=>[i,i+k])).flat();
const parts=boxes.map((box,i)=>{
 const half=mul(box.params.size,.5), p=box.pos;
 const pts=Array.from({length:8},(_,j)=>add(p,half.map((v,k)=>(j&(1<<k))?v:-v)));
 const rgb=box.params.color.match(/../g).map(s=>parseInt(s,16));
 return {i,p,pts,half,rgb,id:box.id,min:pts[0],max:pts[7],flat:box.params.size[1]<.14&&box.params.size[0]*box.params.size[2]>8}
});
const solid=parts.filter(b=>!b.flat), subject=solid.length?solid:parts;
const bounds=[Math.min,Math.max].map((fn,j)=>[0,1,2].map(k=>fn(...subject.map(b=>(j?b.max:b.min)[k]))));
const centre=mul(add(...bounds),.5), extent=sub(bounds[1],bounds[0]), span=Math.max(.5,...extent);
let mode="photo", chosen=0, drag=null, cursor=null, requested=false, down=new Set(),last=0;
let yaw,pitch,radius,here,focus;
function reset(){
 here=eye.slice();focus=centre.slice();cursor=null;
 yaw=Math.atan2(C.rotation[2][0],-C.rotation[2][2]);pitch= Math.asin(C.rotation[2][1]);
 radius=1.36*Math.max(Math.hypot(extent[0],extent[2]) / Math.min(1.7,ratio),extent[1]*1.3,.5);
 if(mode==="orbit")pitch=-.42;
 if(mode==="walk")here[1]=Math.max(1.55,Math.min(here[1],1.85));
 draw()
}
function choose(index){
 chosen=index;
 Array.from($("parts").children).forEach((b,i)=>b.setAttribute("aria-pressed",i===index));
 const p=boxes[index];
 text("selection",p.id+"  ·  Mitte in m  "+p.pos.map(x=>fmt(x)).join(" / "));
 if(mode==="orbit")focus=p.pos.slice();
 draw()
}
text("count","X × Y × Z  /  M");
parts.forEach((b,i)=>{
 const btn=el($("parts"),"button");el(btn,"i").style.background="#"+boxes[i].params.color;
 el(btn,"span",b.id);el(btn,"b",boxes[i].params.size.map(n=>fmt(n)).join(" × "));
 btn.onclick=()=>choose(i)
});
const modes={
 photo:"Maus bewegen oder tippen, um die Position auf der gewählten Höhe abzulesen. Leertaste halten für das Foto allein.",
 orbit:"Ziehen zum Drehen, Mausrad zum Zoomen. Ein Bauteil auswählen, um es zu umkreisen.",
 walk:"Mit W A S D oder den Pfeiltasten laufen. Mit gedrückter Maustaste umsehen. Auf dem Touchscreen auf der linken Seite zum Laufen ziehen.",
 map:"Aufsicht mit Kamerastandpunkt. Die gestrichelte Kontur zeigt das ausgewählte Bauteil."
};
function switchTo(next){
 mode=next;down.clear();drag=null;
 for(const k of Object.keys(modes))$(k).setAttribute("aria-pressed",k===mode);
 $("layers").hidden=mode!=="photo";$("study").hidden=mode!=="photo";
 if(!$("study").naturalWidth&&$("study").complete)$("missing").hidden=mode!=="photo";
 canvas.className=(mode==="walk"||mode==="orbit")?"drag":"";
 text("help",modes[mode]);reset()
}
for(const k of Object.keys(modes))$(k).onclick=()=>switchTo(k);
$("reset").onclick=reset;
for(const k of ["volumes","grid","level","cross","lines"])$(k).oninput=draw;
function line(a,b,color,width=1){
 ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.lineWidth=width;ctx.strokeStyle=color;ctx.stroke()
}
function pin(p,r,color,outline=false){
 ctx.beginPath();ctx.arc(p[0],p[1],r,0,Math.PI*2);
 if(outline){ctx.lineWidth=2;ctx.strokeStyle=color;ctx.stroke()}else{ctx.fillStyle=color;ctx.fill()}
}
function local(p,origin,basis){return basis.map(axis=>dot(axis,sub(p,origin)))}
function project(v,f,middle){return [middle[0]+v[0]*f/v[2],middle[1]+v[1]*f/v[2]]}
function cut(a,b,z){return add(a,mul(sub(b,a),(z-a[2])/(b[2]-a[2])))}
const green="#6bffd4", gold="#ffb169", ice="#f4fff9";
function reference(){
 ctx.clearRect(0,0,W,H);
 const scale=W/w, focal=C.focal_px*scale, middle=[(C.principal[0]+.5)*scale,(C.principal[1]+.5)*scale];
 const toPx=p=>mul(add(p,[.5,.5]),scale);
 const p2=v=>project(v,focal,middle);
 text("stamp",down.has("Space")?"Original":"PERSPEKTIVE  /  "+fmt(C.fov,1)+"°");
 const edges3=(p,q,color,width)=>{
  let a=local(p,eye,C.rotation),b=local(q,eye,C.rotation);
  if(a[2]<.01&&b[2]<.01)return;
  if(a[2]<.01)a=cut(a,b,.01);else if(b[2]<.01)b=cut(b,a,.01);
  line(p2(a),p2(b),color,width)
 };
 if(down.has("Space"))return;
 const y=clamp(Number($("level").value)||0,-1e4,1e4);
 if($("grid").checked){
  const step=Math.pow(10,Math.floor(Math.log10(span/12)));
  const gap=span/step>30?step*5:step;
  for(let i=-38;i<=38;i++){
   const k=i*gap, r=gap*38,color=i?"#61ebe875":"#9dffe6f0";
   edges3([k,y,-r],[k,y,r],color,i?1.2:3);
   edges3([-r,y,k],[r,y,k],color,i?1.2:3)
  }
 }
 if($("volumes").checked)for(const b of parts){
  if(b.flat&&chosen!==b.i)continue;
  const active=b.i===chosen;
  for(const [i,j] of edges){
   edges3(b.pts[i],b.pts[j],"#06141b9e",active?5:3.2);
   edges3(b.pts[i],b.pts[j],active?gold:green,active?2.8:1.55)
  }
 }
 if($("lines").checked){
  for(const [k,c] of [["x_lines","#ff824e"],["z_lines","#b0abff"],["y_lines","#7af398"]]){
   for(const [x,y,a,b] of G[k]){
    line(toPx([x,y]),toPx([a,b]),c,3);pin(toPx([x,y]),4,c);pin(toPx([a,b]),4,c)
   }
  }
  line(toPx(G.scale.base),toPx(G.scale.top),ice,3)
 }
 if($("cross").checked)for(const q of Object.values(controls)){
  const pt=toPx(q.pixel),other=toPx(q.projected);
  pin(pt,11,"#090d14d9");pin(other,6.5,q.ok?green:"#ff6243",true);
  line(add(pt,[-6,0]),add(pt,[6,0]),gold,2.4);line(add(pt,[0,-6]),add(pt,[0,6]),gold,2.4)
 }
 if(!cursor){text("readout","Punkt im Foto wählen");return}
 const [x,z]=cursor, m=[(x-middle[0])/focal,(z-middle[1])/focal,1];
 const dir=[0,1,2].map(k=>m.reduce((v,s,j)=>v+s*C.rotation[j][k],0));
 const t=(y-eye[1])/dir[1],a=add(eye,mul(dir,t));
 const tag=fmt(x/scale-.5,0)+" / "+fmt(z/scale-.5,0)+" px";
 text("readout",tag+((t>0&&t<1e4)?"    X "+fmt(a[0])+" · Z "+fmt(a[2])+" m":"    außerhalb der Ebene"));
 pin(cursor,7,"#0c1826",true);pin(cursor,5,ice,true)
}
// Software scan conversion. Each clipped face uses an affine inverse-depth ramp.
// A depth test keeps the interior visible under a low roof from either side.
const image=ctx.createImageData(W,H),buffer=new Uint32Array(image.data.buffer);
const little=new Uint8Array(new Uint32Array([1]).buffer)[0]===1;
function rgb(r,g,b){
 const c=clamp(Math.round(r),0,255),d=clamp(Math.round(g),0,255),e=clamp(Math.round(b),0,255);
 return little?(255<<24)|(e<<16)|(d<<8)|c:(c<<24)|(d<<16)|(e<<8)|255
}
const depth=new Float32Array(W*H),material=new Int16Array(W*H),back=new Uint32Array(W*H);
for(let y=0;y<H;y++){
 const v=Math.min(1,1.8*y/H);
 back.fill(rgb(26+78*v,46+85*v,61+82*v),y*W,(y+1)*W)
}
function face(poly,f,color,identity){
 const clipped=[];
 for(let j=0;j<poly.length;j++){
  const a=poly[(j+poly.length-1)%poly.length],b=poly[j];
  if((a[2]<.02)!==(b[2]<.02))clipped.push(cut(a,b,.02));
  if(b[2]>=.02)clipped.push(b)
 }
 if(clipped.length<3)return;
 const p=clipped.map(a=>[...project(a,f,[W/2,H/2]),1/a[2]]);
 const begin=Math.max(0,Math.ceil(Math.min(...p.map(a=>a[1]))-.5));
 const end=Math.min(H,Math.ceil(Math.max(...p.map(a=>a[1]))-.5));
 for(let row=begin;row<end;row++){
  const y=row+.5;let l=Infinity,r=-Infinity,a0=0,b0=0;
  for(let i=0;i<p.length;i++){
   const a=p[i],b=p[(i+1)%p.length];
   if((a[1]>y)===(b[1]>y))continue;
   const mix=(y-a[1])/(b[1]-a[1]),x=a[0]+(b[0]-a[0])*mix,z=a[2]+(b[2]-a[2])*mix;
   if(x<l){l=x;a0=z}
   if(x>r){r=x;b0=z}
  }
  if(r<=l)continue;
  const left=Math.max(0,Math.ceil(l-.5)),right=Math.min(W,Math.ceil(r-.5)),dz=(b0-a0)/(r-l);
  let z=a0+(left+.5-l)*dz;
  for(let j=row*W+left,stop=row*W+right;j<stop;j++,z+=dz)if(z>depth[j]){
   depth[j]=z;buffer[j]=color;material[j]=identity
  }
 }
}
function basis(){
 const co=Math.cos(yaw),si=Math.sin(yaw),a=Math.cos(pitch),b=Math.sin(pitch);
 return [[co,0,si],[si*b,-a,-co*b],[si*a,b,-co*a]]
}
function camera(){
 const B=basis(),walk=mode==="walk",origin=walk?here:sub(focus,mul(B[2],radius)),f=H/(2*Math.tan(walk ? .61 : .485));
 buffer.set(back);depth.fill(0);material.fill(-1);
 const light=[.75,.54,.91,.69,.43,1.07],sun=[-.39,0,.32];
 const eyeAbove=origin[1]>.005;
 const view=p=>local(p,origin,B);
 // One-meter reference floor. Purely a guide, independent of the export.
 if(eyeAbove){
  const half=Math.max(40,3*span);
  const corners=[[-half,0,-half],[half,0,-half],[half,0,half],[-half,0,half]];
  face(corners.map(view),f,rgb(93,108,109),-2);
  const floor=parts.find(b=>b.flat&&Math.abs(b.max[1])<.001);
  if(floor)face(faces[5].map(i=>view(floor.pts[i])),f,rgb(96,107,111),-2);
  for(const u of solid){
   if(u.max[1]<=0)continue;
   for(const side of faces){
    const projected=side.map(i=>{
     const p=u.pts[i];return view([p[0]+sun[0]*p[1],.001,p[2]+sun[2]*p[1]])
    });
    face(projected,f,rgb(62,78,83),-3)
   }
  }
  // A grid is clipped by all solid geometry.
  const ranges=Math.min(90,Math.max(28,Math.round(span*1.6)));
  for(let j=-ranges;j<=ranges;j++){
   const size=j%5===0 ? .016 : .007,p=[[-size,.002,-ranges],[-size,.002,ranges],[size,.002,ranges],[size,.002,-ranges]];
   const tint=j%5===0?rgb(120,136,137):rgb(104,121,123);
   face(p.map(([x,y,z])=>view([x+j,y,z])),f,tint,-3);
   face(p.map(([x,y,z])=>view([z,y,x+j])),f,tint,-3)
  }
 }
 for(const b of parts){
  if(eyeAbove&&b.flat&&Math.abs(b.max[1])<.001)continue;
  const points=b.pts.map(view);
  for(let k=0;k<6;k++){
   const axis=[2,2,0,0,1,1][k],sign=(k%2)?1:-1;
   if(sign*(origin[axis]-b.p[axis])<b.half[axis])continue;
   const tinted=b.i===chosen?[255,164,92]:b.rgb;
   face(faces[k].map(i=>points[i]),f,rgb(...tinted.map((value,i)=>value*light[k]+[2,5,9][i])),b.i)
  }
 }
 for(let p=0;p<buffer.length-W-1;p++){
  const id=material[p];
  if(id>=0&&(material[p+1]!==id||material[p+W]!==id))buffer[p]=id===chosen?rgb(255,221,154):rgb(43,58,65)
 }
 ctx.putImageData(image,0,0);
 text("stamp",walk?"GEHEN  /  WASD":"VOLUMEN  /  "+parts[chosen].id);
 text("readout",walk?"X "+fmt(here[0])+" · Y "+fmt(here[1])+" · Z "+fmt(here[2])+" m":"Abstand zum Drehpunkt "+fmt(radius)+" m")
}
function plan(){
 ctx.fillStyle="#101e25";ctx.fillRect(0,0,W,H);
 const e=[0,2].map(k=>Math.min(bounds[0][k],eye[k])),f=[0,2].map(k=>Math.max(bounds[1][k],eye[k]));
 const centre=mul(add(e,f),.5),scale=.81*Math.min(W/Math.max(.3,f[0]-e[0]),H/Math.max(.3,f[1]-e[1]));
 const map=p=>add([W/2,H/2],mul(sub([p[0],p[2]],centre),scale));
 const step=Math.pow(10,Math.ceil(Math.log10(20/scale)));
 for(let j=map([0,0,0])[0]%(step*scale);j<W;j+=step*scale)line([j,0],[j,H],"#25343b");
 for(let j=map([0,0,0])[1]%(step*scale);j<H;j+=step*scale)line([0,j],[W,j],"#25343b");
 for(const b of [...parts].sort((a,b)=>a.i===chosen?1:b.i===chosen?-1:b.max[1]-a.max[1])){
  if(b.flat)continue;
  const q=map(b.min),sz=mul([b.half[0],b.half[2]],2*scale);
  const color=b.i===chosen?gold:"#"+boxes[b.i].params.color;
  ctx.fillStyle=color+"35";ctx.fillRect(...q,...sz);ctx.strokeStyle=color;ctx.lineWidth=2;
  if(b.i===chosen)ctx.setLineDash([9,6]);
  ctx.strokeRect(...q,...sz);ctx.setLineDash([])
 }
 const at=map(eye);
 for(const sign of [-1,1]){
  const p=add(eye,mul(add(C.rotation[2],mul(C.rotation[0],sign*w*.5/C.focal_px)),span));
  line(at,map(p),"#7bdfc4bc",2)
 }
 pin(at,10,green);pin(at,4,"#12282a");
 text("stamp","GRUNDRISS  /  X · Z");text("readout","Raster "+fmt(step,step<1?2:0)+" m  ·  Kamera in Mint")
}
function step(t){
 const elapsed=Math.min(.06,(t-last)/1000);
 last=t;
 if(mode==="walk"){
  const pressed=(k,l)=>Number(down.has(k)||down.has(l));
  const touch=drag&&drag.joystick;
  const a=pressed("KeyW","ArrowUp")-pressed("KeyS","ArrowDown")+(touch?drag.forward:0);
  const b=pressed("KeyD","ArrowRight")-pressed("KeyA","ArrowLeft")+(touch?drag.right:0);
  if(a||b){
   const v=(down.has("ShiftLeft")?5:2.9)*elapsed/Math.max(1,Math.hypot(a,b));
   const delta=[(a*Math.sin(yaw)+b*Math.cos(yaw))*v,0,(b*Math.sin(yaw)-a*Math.cos(yaw))*v];
   for(const k of [0,2]){
    const p=here.slice();p[k]+=delta[k];
    if(!solid.some(o=>o.min[1]<p[1]+.05&&o.max[1]>.07&&Math.abs(p[0]-o.p[0])<o.half[0]+.14&&Math.abs(p[2]-o.p[2])<o.half[2]+.14))here=p
   }
   draw()
  }
 }
}
function draw(){
 if(requested)return;
 requested=true;
 requestAnimationFrame(t=>{
  requested=false;step(t);
  if(mode==="photo")reference();
  else if(mode==="map")plan();
  else camera()
 })
}
canvas.onpointerdown=e=>{
 canvas.focus({preventScroll:true}); canvas.setPointerCapture(e.pointerId);
 drag={x:e.clientX,y:e.clientY,yaw,pitch,joystick:e.pointerType==="touch"&&mode==="walk"&&e.offsetX<canvas.clientWidth*.43,right:0,forward:0};
 canvas.onpointermove(e)
};
canvas.onpointermove=e=>{
 const b=canvas.getBoundingClientRect();
 cursor=[(e.clientX-b.left)*W/b.width,(e.clientY-b.top)*H/b.height];
 if(drag){
  const x=e.clientX-drag.x,y=e.clientY-drag.y;
  if(drag.joystick){drag.forward=clamp(-y/55,-1,1);drag.right=clamp(x/55,-1,1)}
  else{yaw=drag.yaw+x*4/b.width;pitch=clamp(drag.pitch-y*3/b.height,-1.47,1.47)}
 }
 if(drag||mode==="photo")draw()
};
canvas.onlostpointercapture=canvas.onpointercancel=canvas.onpointerup=()=>{drag=null};
canvas.onwheel=e=>{
 if(mode!=="orbit")return;
 e.preventDefault();radius=clamp(radius*Math.exp(e.deltaY*.0012),.15,span*12);draw()
};
const keys=["KeyW","KeyS","KeyA","KeyD","ArrowUp","ArrowLeft","ArrowRight","ArrowDown","Space","ShiftLeft"];
window.addEventListener("keydown",e=>{
 if(e.target.tagName==="INPUT"||!keys.includes(e.code))return;
 if(mode!=="walk"&&(mode!=="photo"||e.code!=="Space"))return;
 if(e.code==="Space"&&e.target.tagName==="BUTTON")return;
 e.preventDefault();down.add(e.code);draw()
});
window.addEventListener("keyup",e=>{if(down.delete(e.code))draw()});
window.addEventListener("blur",()=>{drag=null;down.clear();draw()});
choose(0);switchTo("photo");
