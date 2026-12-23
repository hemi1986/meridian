"use strict";
const $=id=>document.getElementById(id);
const spec=JSON.parse($("data").textContent);
$("data").remove();
const {width:w,height:h,components,active,frame,selected,size}=spec;
const canvas=$("view"),ctx=canvas.getContext("2d",{alpha:false});
canvas.width=w;canvas.height=h;
const image=ctx.createImageData(w,h);
$("stage").classList.toggle("portrait",h>w);
$("proof").src=spec.proof;
$("frame").textContent="BILD "+String(frame).padStart(4,"0")+" / "+spec.fps+" FPS";
$("format").textContent="EXR "+size.join(" × ")+"   /   SDR-PROBE "+w+" × "+h+"   /   LINEAR REC.709";
$("id").textContent="SET "+spec.source.slice(0,14);
const labels={sky:"Himmel",direct:"Direktlicht",bounce:"Indirektes Licht",reflection:"Spiegelung",emission:"Eigenleuchten",diffusion:"Streuung im Material",runoff:"Wasserlauf",rain:"Regen",particles:"Partikel",panes:"Glasscheiben",plates:"Aufnahmen",haze:"Dunst"};
const tooltips={
    mix:"Die Regler verändern das lineare Filmbild vor der SDR-Umwandlung.",
    mask:selected.length?"Ausgewählt  ·  "+selected.join(", "):"Keine Auswahl. Beim Rendern mit --mask ein undurchsichtiges Objekt angeben.",
    coverage:"Anteil der Abtastungen, die eine deckende Oberfläche getroffen haben.",
    depth:"Kameratiefe in Metern  ·  Weiß bei "+spec.depth[0].toFixed(2)+" m, Schwarz ab "+spec.depth[1].toFixed(2)+" m oder im Hintergrund.",
    normal:"Flächennormalen in Weltkoordinaten, dargestellt als Rot für X, Grün für Y und Blau für Z.",
    motion:"Bewegung zum nächsten Bild in Pixeln. Rot nach rechts, Grün nach unten. Mittelgrau ist Ruhe. Skala ±"+spec.level.toFixed(2)+" px.",
    valid:"Weiße Stellen besitzen einen Vorwärtsvektor, auch wenn sie im nächsten Bild verdeckt werden.",
    visible:"Weiß zeigt Übereinstimmung mit der Tiefe im nächsten Bild. Grau zeigt teilweise Deckung. An einem Schnitt bleibt die Karte schwarz."
};
if(!spec.maps.visible)document.querySelector('[data-view="visible"]').remove();
let mix=Object.fromEntries(components.map(k=>[k,1]));
let mode="mix",paired=false,ready=false,queued=false;
const planes={},controls={},memory={};
function text(id,message){$(id).textContent=message}
function updateCut(){
    const reveal=ready&&paired&&mode==="mix";
    $("line").hidden=$("ruler").hidden=!reveal;
    $("proof").hidden=ready&&!reveal;
    $("compare").setAttribute("aria-pressed",String(reveal));
    $("ruler").style.left=$("line").value+"%";
    $("proof").style.clipPath=reveal?"inset(0 "+(100-$("line").value)+"% 0 0)":"none";
}
function view(id){
    mode=id;
    for(const button of document.querySelectorAll("[data-view]"))button.setAttribute("aria-pressed",String(button.dataset.view===id));
    $("map").hidden=id==="mix";
    if(id!=="mix")$("map").src=spec.maps[id];
    text("legend",tooltips[id]);
    $("compare").disabled=!ready||id!=="mix";
    $("png").disabled=!ready||id!=="mix";
    updateCut();
}
const table=new Uint8ClampedArray(32769);
for(let i=0;i<table.length;i++){
    const t=i/2048, x=Math.max(0,t*(2.43*t+.106)/(t*(2.472*t+.806)+.274)-.00052);
    table[i]=255*(x<.0031308?12.92*x:1.055*Math.pow(x,1/2.4)-.055);
}
function channel(v){return table[Math.min(32768,Math.max(0,Math.round(v*2048)))]}
const linear=new Float32Array(w*h*3);
function paint(){
    queued=false;
    const px=image.data;
    let changed=0,negative=0;
    linear.set(planes.beauty);
    for(const key of components){
        const scale=mix[key]-1;
        if(!scale)continue;
        changed++;
        const buf=planes[key];
        for(let i=0;i<linear.length;i++)linear[i]+=scale*buf[i];
    }
    for(let i=0,j=0;i<linear.length;i+=3,j+=4){
        if(Math.min(linear[i],linear[i+1],linear[i+2])<-.00001)negative++;
        const r=Math.max(0,linear[i]),g=Math.max(0,linear[i+1]),b=Math.max(0,linear[i+2]);
        const y=.2126*r+.7152*g+.0722*b,t=Math.max(0,Math.min(1,(y-1.48)/(5-1.48)));
        const sat=.078+.223*t*t*(3-2*t);
        px[j]=channel(r+(y-r)*sat);px[j+1]=channel(g+(y-g)*sat);px[j+2]=channel(b+(y-b)*sat);px[j+3]=255;
    }
    ctx.putImageData(image,0,0);
    text("changes",changed?(changed===1?"1 Kanal geändert":changed+" Kanäle geändert"):"Originalwerte");
    if(mode==="mix")text("legend",negative>0?("In "+(100*negative/(w*h)).toLocaleString("de-DE",{maximumFractionDigits:2})+" % der Pixel entstehen negative Werte. Prüfe die Regler vor dem Export."):tooltips.mix);
}
function set(key,v){
    mix[key]=v;
    const {value,input,toggle}=controls[key];
    input.value=Math.round(v*100);
    value.textContent=input.value+" %";
    toggle.classList.toggle("muted",v===0);
    toggle.setAttribute("aria-pressed",String(v!==0));
    if(mode!=="mix")view("mix");
    if(ready&&!queued){queued=true;requestAnimationFrame(paint)}
}
function slider(key){
    const row=document.createElement("div");
    row.className="fader"+(active[key]?"":" dim");
    row.style.setProperty("--tone",components.indexOf(key)<5?"var(--copper)":"var(--accent)");
    const top=document.createElement("div");top.className="faderTop";
    const toggle=document.createElement("button"),input=document.createElement("input"),value=document.createElement("output");
    toggle.textContent=labels[key];
    toggle.title=active[key]?"Anteil aus- oder einschalten":"Dieser Anteil ist im ausgewählten Bild leer.";
    input.type="range";input.id="f-"+key;input.min="0";input.max="250";input.step="1";
    input.setAttribute("aria-label",labels[key]+" in Prozent");value.setAttribute("for",input.id);
    input.oninput=()=>set(key,Number(input.value)/100);
    input.ondblclick=()=>set(key,1);
    toggle.onclick=()=>{if(mix[key]>0){memory[key]=mix[key];set(key,0)}else set(key,memory[key]||1)};
    input.disabled=toggle.disabled=!active[key];
    controls[key]={value,input,toggle};
    set(key,1);
    top.append(toggle,value);row.append(top,input);
    $("faders").append(row);
}
async function unpack(code){
    const raw=atob(code),bits=new Uint8Array(raw.length);
    for(let i=0;i<raw.length;i++)bits[i]=raw.charCodeAt(i);
    const stream=new Blob([bits]).stream().pipeThrough(new DecompressionStream("deflate"));
    const bytes=new Uint8Array(await new Response(stream).arrayBuffer());
    if(bytes.length!==w*h*12)throw new Error("Falsche Ebenengröße");
    const buf=new Uint8Array(bytes.length),n=bytes.length/4;
    for(let b=0;b<4;b++)for(let i=0;i<n;i++)buf[i*4+b]=bytes[b*n+i];
    return new Float32Array(buf.buffer);
}
function save(blob,ext){
    const link=document.createElement("a");
    const url=URL.createObjectURL(blob);
    link.href=url;link.download="Meridian-"+String(frame).padStart(6,"0")+"."+ext;
    link.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
async function init(){
    for(const button of document.querySelectorAll("[data-view]"))button.onclick=()=>view(button.dataset.view);
    for(const k of ["beauty",...components]){
        planes[k]=await unpack(spec.planes[k]);
        delete spec.planes[k];
    }
    for(const key of components){
        if(key==="sky"||components.indexOf(key)===5){
            const label=document.createElement("h2");label.textContent=key==="sky"?"Beleuchtung":"Effekte";
            $("faders").append(label);
        }
        slider(key);
    }
    $("compare").onclick=()=>{paired=!paired;updateCut()};
    $("line").oninput=updateCut;
    $("reset").onclick=()=>{for(const key of components){memory[key]=1;set(key,1)}paired=false;view("mix")};
    $("save").onclick=()=>{
        const look={version:spec.version,source:spec.source,gains:mix};
        save(new Blob([JSON.stringify(look,null,2)],{type:"application/json"}),"json");
    };
    $("png").onclick=()=>{if(queued)paint();canvas.toBlob(blob=>save(blob,"png"))};
    ready=true;
    $("reset").disabled=$("save").disabled=false;
    paint();view("mix");
    document.body.dataset.ready="yes";
}
init().catch(err=>{text("legend","Der Mischer benötigt einen aktuellen Browser mit DecompressionStream. Die Bildkanäle sind auch direkt aus der EXR-Datei lesbar.");console.error(err)});
