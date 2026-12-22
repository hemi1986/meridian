"use strict";
const $=id=>document.getElementById(id);
const {summary:s,images}=JSON.parse($("data").textContent);
$("data").remove();
const {frames,window:span,settings:cfg}=s;
const w=2*Math.round(cfg.height*8/9),h=cfg.height;
const patches={satin:["Seidenmatt",.205],gray:["Graukarte",.5],polish:["Poliert",.795]};
let patch="polish",light="soft",frame=Math.floor(frames/2),playing=false,dir=1,token=0,last=0;
const cache=new Map();
const fmt=(n,d=3)=>n.toLocaleString("de-DE",{minimumFractionDigits:d,maximumFractionDigits:d});
const put=(id,t)=>{$(id).textContent=t};
put("format",w+" × "+h+"  /  "+frames+" BILDER  /  "+cfg.gi.toUpperCase());
put("identity","Kamerafahrt  ·  "+s.camera+"    /    SDR-Bildansicht");
for(const id of ["a","b"]){$(id).width=w;$(id).height=h}
$("frame").max=frames-1;
function source(sha){
    if(cache.has(sha))return cache.get(sha);
    const im=new Image();
    const ready=new Promise((resolve,reject)=>{
        im.onload=()=>resolve(im);im.onerror=()=>reject(new Error("Lesefehler"));
        im.src="data:image/png;base64,"+images[sha];
    });
    if(cache.size>=65)cache.delete(cache.keys().next().value);
    cache.set(sha,ready);
    return ready;
}
function state(){
    for(const n of document.querySelectorAll("button[data-light]"))n.setAttribute("aria-pressed",n.dataset.light===light);
    for(const n of document.querySelectorAll("button[data-patch]"))n.setAttribute("aria-pressed",n.dataset.patch===patch);
    const {rows,metrics}=s.lights[light];
    for(const key of ["A","B"]){
        const id=key.toLowerCase(),m=metrics[key][patch];
        put(id+"Name",s.labels[key]+"  ·  "+rows[key].key.slice(0,9));
        put(id+"S",cfg.samples+" Samples");
        put("e"+key,fmt(m.log_rmse,4));
        put("t"+key,fmt(m.temporal_log_rmse,4));
        put("p"+key,fmt(m.temporal_nits_rmse,2)+" cd/m²");
    }
    put("rS",s.reference+" Samples");
    put("heading",patches[patch][0]);
    const a=metrics.A[patch],b=metrics.B[patch];
    put("method","Je "+fmt(a.points,0)+" Messpunkte in den Bildern "+span[0]+" bis "+span.at(-1)+". Beide Durchläufe werden mit derselben Referenz R verglichen.");
    const delta=1-b.temporal_log_rmse/Math.max(1e-10,a.temporal_log_rmse);
    put("caption",Math.abs(a.temporal_log_rmse-b.temporal_log_rmse)<.00005?
        "Die zeitliche Abweichung ist praktisch gleich.":a.temporal_log_rmse<1e-10?
        "Durchlauf A trifft die Referenz in der Bewegung.":"In B ist die zeitliche Abweichung um "+fmt(Math.abs(delta)*100,1)+" % "+(delta>0?"kleiner.":"größer."));
}
function detail(id,img){
    const c=$(id),ctx=c.getContext("2d");
    ctx.imageSmoothingEnabled=false;
    const sw=patch==="gray"?.225*w:.36*w,sh=sw*c.height/c.width;
    ctx.drawImage(img,w*patches[patch][1]-sw*.5,h*(patch==="gray"?.49:.435)-sh*.5,sw,sh,0,0,c.width,c.height);
}
async function show(index){
    const check=++token;
    frame=Math.max(0,Math.min(frames-1,index));
    const {rows}=s.lights[light],r=span.indexOf(frame);
    $("frame").value=frame;
    try{
        const [a,b,ref]=await Promise.all([source(rows.A.images[frame]),source(rows.B.images[frame]),r<0?null:source(rows.R.images[r])]);
        if(check!==token)return;
        $("a").getContext("2d").drawImage(a,0,0);
        $("b").getContext("2d").drawImage(b,0,0);
        detail("ac",a);detail("bc",b);
        $("gap").hidden=!!ref;
        if(ref)detail("rc",ref);else{
            $("rc").getContext("2d").clearRect(0,0,384,188);
            put("gap","Bild "+span[0]+" bis "+span.at(-1));
        }
        put("time","Bild "+String(frame).padStart(2,"0")+" / "+(frames-1));
        put("gA",fmt(rows.A.gray[frame],4));
        put("gB",fmt(rows.B.gray[frame],4));
        document.body.dataset.rendered=[light,frame,patch].join("-");
    }catch(error){setPlay(false);put("time","Bild fehlt");console.error(error)}
}
function tick(t){
    if(!playing)return;
    if(t-last>1000/16){
        last=t;
        if(frame===frames-1)dir=-1;
        if(frame===0)dir=1;
        show(frame+dir);
    }
    animation=requestAnimationFrame(tick);
}
let animation;
function setPlay(v){
    if(v===playing)return;
    playing=v;put("play",v?"Pause":"Abspielen");
    if(v){last=0;animation=requestAnimationFrame(tick)}
    else cancelAnimationFrame(animation);
}
function seek(n){setPlay(false);show(n)}
for(const el of document.querySelectorAll("button[data-light]"))el.onclick=()=>{
    light=el.dataset.light;state();show(frame);
};
for(const el of document.querySelectorAll("button[data-patch]"))el.onclick=()=>{
    patch=el.dataset.patch;state();show(frame);
};
$("play").onclick=()=>setPlay(!playing);
$("ref").onclick=()=>seek(span[Math.floor(span.length/2)]);
$("frame").oninput=e=>seek(Number(e.target.value));
document.addEventListener("visibilitychange",()=>{if(document.hidden)setPlay(false)});
document.addEventListener("keydown",e=>{
    if(e.altKey||e.ctrlKey||e.metaKey||e.target.matches("input,summary"))return;
    if(e.code==="Space"&&!e.target.matches("button")){e.preventDefault();setPlay(!playing)}
    if(e.key==="ArrowLeft"||e.key==="ArrowRight"){
        e.preventDefault();seek(frame+(e.key==="ArrowLeft"?-1:1));
    }
});
state();show(frame);
