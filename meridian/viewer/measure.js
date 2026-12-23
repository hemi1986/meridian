"use strict";
const $=id=>document.getElementById(id);
const report=JSON.parse($("data").textContent);
const image=$("image"), canvas=$("raster"), context=canvas.getContext("2d",{alpha:false});
const viewport=$("viewport"), surface=$("surface"), marks=$("marks");
const fmt=(x,n=4)=>Number(x).toLocaleString("de-DE",{maximumFractionDigits:n});
const metres=v=>fmt(v)+" m", mm=v=>fmt(1000*v,2)+" mm";
const colours={edge:"#77ffe4",line:"#ffad52",test:"#efa5ff",extra:"#fff"};
const actions=[], measured=new Set();
let active,desk,flat=false,layers=true,zoom=1,probes=[],picture;
function text(parent,content,cls="",tag="p"){
    const node=document.createElement(tag);
    if(cls)node.className=cls;
    node.textContent=content;
    $(parent).append(node);
    return node;
}
function pressed(id,active){$(id).setAttribute("aria-pressed",String(active))}
function project(h,[x,y]){
    const z=h[2][0]*x+h[2][1]*y+h[2][2];
    return z>1e-9?[(h[0][0]*x+h[0][1]*y+h[0][2])/z,(h[1][0]*x+h[1][1]*y+h[1][2])/z]:null;
}
const outside=uv=>!uv||uv.some(x=>x<-1e-7||x>1+1e-7);
let view;
function envelope(){
    if(!desk)return;
    const points=[[0,0],[1,1]];
    for(const m of [...desk.checks,active.m].filter(Boolean)){
        for(const [x,y] of m.endpoints_m)points.push([x/desk.width_m,y/desk.height_m]);
    }
    const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]);
    const x=Math.min(...xs),y=Math.min(...ys);
    const w=Math.max(...xs)-x,h=Math.max(...ys)-y;
    return {x:x-w*.055,y:y-h*.055,w:1.11*w,h:1.11*h,aspect:w*desk.width_m/(h*desk.height_m)};
}
function original(x,y){
    return project(desk.unit_to_image,[view.x+x*view.w,view.y+y*view.h]);
}
function rectified(p){
    const [x,y]=project(desk.image_to_unit,p);
    return [(x-view.x)/view.w,(y-view.y)/view.h];
}
function draw(){
    const w=picture.width,h=picture.height;
    if(!flat){
        canvas.width=w; canvas.height=h;
        context.putImageData(picture,0,0);
    }else{
        // Inverse mapping of display samples only. The command-line report
        // is the authority on the original marks and measured dimensions.
        const aspect=view.aspect;
        const rw=canvas.width=Math.max(1,Math.round(2048*Math.min(aspect,1)));
        const rh=canvas.height=Math.max(1,Math.round(2048*Math.min(1/aspect,1)));
        const dst=context.createImageData(rw,rh);
        const s=picture.data,d=dst.data;
        for(let j=0,k=0;j<rh;j++){
            for(let i=0;i<rw;i++,k+=4){
                const uv=original((i+.5)/rw,(j+.5)/rh);
                if(outside(uv)){d[k+3]=255; continue}
                const [u,v]=uv;
                const x=Math.min(w-1,Math.max(0,u*w-.5)),y=Math.min(h-1,Math.max(0,v*h-.5));
                const xi=Math.floor(x),yi=Math.floor(y),a=x-xi,b=y-yi;
                const p=4*(yi*w+xi),q=p+(xi+1<w?4:0),r=yi+1<h?4*w:0;
                for(let c=0;c<3;c++){
                    const top=s[p+c]*(1-a)+s[q+c]*a, bottom=s[p+r+c]*(1-a)+s[q+r+c]*a;
                    d[k+c]=top*(1-b)+bottom*b;
                }
                d[k+3]=255;
            }
        }
        context.putImageData(dst,0,0);
    }
    fit(true);
}
function fit(center=false){
    const aspect=flat?view.aspect:report.upright_size[0]/report.upright_size[1];
    const width=Math.max(1,Math.min(viewport.clientWidth,viewport.clientHeight*aspect)*zoom);
    surface.style.width=width+"px"; surface.style.height=(width/aspect)+"px";
    $("bed").style.width=Math.max(width,viewport.clientWidth)+"px";
    if(center){
        viewport.scrollLeft=(viewport.scrollWidth-viewport.clientWidth)/2;
        viewport.scrollTop=(viewport.scrollHeight-viewport.clientHeight)/2;
    }
    overlay();
}
function line(pair,stroke,width=2,dashed=false,points=false){
    const [[x1,y1],[x2,y2]]=flat?pair.map(rectified):pair;
    const mark=(a,b,c,d,size,tone,dash)=>{
        const node=document.createElementNS("http://www.w3.org/2000/svg","line");
        for(const [k,v] of Object.entries({x1:a*1000,y1:b*1000,x2:c*1000,y2:d*1000,stroke:tone,"stroke-width":size}))node.setAttribute(k,v);
        if(dash)node.setAttribute("stroke-dasharray","5 5");
        marks.append(node);
    };
    if(width>1)mark(x1,y1,x2,y2,width+2,"#06181aac",dashed);
    mark(x1,y1,x2,y2,width,stroke,dashed);
    if(points){
        const dx=.00001/Math.max(1,surface.clientWidth);
        for(const [x,y] of [[x1,y1],[x2,y2]]){
            mark(x,y,x+dx,y,10,"#081516",false);mark(x,y,x+dx,y,6,stroke,false);
        }
    }
}
function overlay(){
    marks.replaceChildren();
    if(layers){
        if(desk){
            for(const segment of desk.grid)line(segment,"#cbf3f681",1);
            const c=desk.corners;
            c.forEach((v,i)=>line([v,c[(i+1)%4]],colours.edge,2,false,true));
            for(const check of desk.checks)line(check.span,colours.test,2,true,true);
        }else if(active.m)line(active.m.baseline,colours.edge,2,false,true);
        if(active.m)line(active.m.span,colours.line,3,false,true);
    }
    if(probes.length)line([probes[0],probes.at(-1)],colours.extra,2,true,true);
}


function result(){
    for(const id of ["readout","basis","checks"])$(id).replaceChildren();
    const m=active.m;
    if(m){
        text("readout",metres(m.value_m),"value");
        text("readout",fmt(m.span_px,2)+" px im Original","hint");
        if(desk){
            text("readout","1 px Versatz  ·  bis "+mm(m.shift_m),"stat");
            if(m.max_shift_m)text("readout","Grenzwert "+mm(m.max_shift_m),m.shift_m>m.max_shift_m?"alert":"hint");
            if(m.extrapolated)text("readout","Außerhalb des Bezugsrechtecks. Lage der Strecke prüfen.","alert");
            if(!m.ok)text("readout","Die Strecke erfüllt die Vorgaben der Regie nicht.","alert");
        }
    }
    if(desk){
        text("basis",active.plane,"","h3");
        text("basis",metres(desk.width_m)+" × "+metres(desk.height_m),"stat");
        text("basis",(desk.basis==="assumed"?"Angenommen":"Gemessen")+" · "+desk.assumption);
        text("checks","Kontrollmaße","","h3");
        if(!desk.checks.length)text("checks","Es fehlt eine unabhängige Kontrollstrecke.","hint");
        for(const c of desk.checks){
            text("checks",c.id+"  ·  "+metres(c.value_m),"stat");
            text("checks","Soll "+metres(c.expected_m)+" ± "+mm(c.tolerance_m));
            text("checks",(c.ok?"Passt":"Prüfen")+" · Abweichung "+(c.delta_m>0?"+":"")+mm(c.delta_m),c.ok?"hint":"alert");
            text("checks","1 px Versatz · bis "+mm(c.shift_m)+(c.max_shift_m?" · Grenze "+mm(c.max_shift_m):""),"hint");
            if(c.extrapolated)text("checks","Kontrolle außerhalb des Rechtecks.","alert");
        }
    }else{
        text("basis","Einfaches Bezugsmaß","","h3");
        text("basis",metres(m.baseline_m)+" · "+fmt(m.baseline_px,2)+" px","stat");
        text("basis",m.assumption);
        text("basis","Diese Messung setzt gleiche perspektivische Verkürzung beider Strecken voraus.","hint");
    }
}
function ruler(){
    $("ruler").hidden=!desk;
    $("clear").disabled=!probes.length;
    $("span").hidden=true;
    let message="Wähle zwei Punkte auf der markierten Fläche. Der Prüfbericht bleibt unverändert.";
    if(probes.length===1)message="Wähle das Ende der Strecke.";
    if(probes.length===2){
        const [a,b]=probes.map(p=>project(desk.image_to_unit,p));
        const length=Math.hypot((b[0]-a[0])*desk.width_m,(b[1]-a[1])*desk.height_m);
        const outer=outside(a)||outside(b);
        message="Hilfslinie · "+metres(length)+(outer?" · außerhalb des Rechtecks":"")+" · Neue Strecke mit einem Klick beginnen.";
        $("span").value='"span": '+JSON.stringify(probes.map(p=>p.map(x=>+x.toFixed(8))));
        $("span").hidden=false;
    }
    $("help").textContent=message;
    overlay();
}
function choose(index){
    active=actions[index];
    desk=active.p;
    view=envelope();
    $("flat").disabled=!desk;
    flat=flat&&!!desk;
    pressed("flat",flat); pressed("native",!flat);
    probes=[]; result(); draw(); ruler();
}
function setup(){
    $("file").textContent=report.source;
    $("size").textContent=report.upright_size.map(v=>fmt(v)).join(" × ")+" px";
    $("digest").textContent="SHA-256 · "+report.sha256;
    const attr=report.attribution;
    if(attr){
        text("source","Bildquelle","","h3");
        const byline=text("source","");
        for(const part of (attr.credit||report.file).split(/(https?:\/\/[^\s]+)/i)){
            if(!/^https?:\/\//i.test(part)){byline.append(document.createTextNode(part));continue}
            const a=document.createElement("a");
            a.href=part;a.rel="noreferrer noopener";a.target="_blank";a.textContent=part;
            byline.append(a);
        }
        if(/^https?:\/\/[^\s]+$/i.test(attr.url||"")){
            const a=text("source","Original öffnen ↗","","a");
            a.href=attr.url;a.rel="noreferrer noopener";a.target="_blank";
        }
        text("source","Sichtkopie in Meridian · mit Messlinien, optionaler Entzerrung und bis zu 2.560 Pixeln Kantenlänge.");
    }
    $("status").textContent=report.ok?"Vorgaben erfüllt":"Prüfung offen";
    if(!report.ok)$("status").classList.add("alert");
    for(const o of report.observations){
        for(const m of o.measurements){
            const p=o.planes[m.plane];
            if(p)measured.add(p);
            actions.push({m,p,plane:m.plane,label:m.object+"."+m.field});
        }
        for(const [plane,p] of Object.entries(o.planes))if(!measured.has(p))actions.push({p,plane,label:plane+" · Kontrolle"});
    }
    actions.forEach(({label,m,p},idx)=>{
        const option=text("targets",(idx+1)+"  /  "+label+((m?.ok===false||p?.ok===false)?" · prüfen":""),"","option");
        option.value=String(idx);
    });
    $("targets").onchange=e=>choose(+e.target.value);
    for(const id of ["flat","native"])$(id).onclick=()=>{
        flat=id==="flat";
        pressed("flat",flat);pressed("native",!flat);draw();
    };
    const factors={one:1,two:2,four:4};
    for(const id of Object.keys(factors))$(id).onclick=()=>{
        zoom=factors[id];
        for(const name of Object.keys(factors))pressed(name,name===id);
        fit(true);
    };
    $("show").onclick=()=>{layers=!layers;pressed("show",layers);overlay()};
    $("clear").onclick=()=>{probes=[];ruler()};
    $("span").onclick=()=>{$("span").select()};
    surface.onclick=e=>{
        if(!desk)return;
        const rect=surface.getBoundingClientRect();
        const point=[(e.clientX-rect.left)/rect.width,(e.clientY-rect.top)/rect.height];
        if(!flat&&!project(desk.image_to_unit,point)){
            $("help").textContent="Dieser Punkt liegt jenseits der kalibrierten Ebene.";
            return;
        }
        const uv=flat?original(...point):point;
        if(outside(uv))return;
        if(probes.length===2)probes=[];
        probes.push(uv);
        ruler();
    };
    canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;
    context.drawImage(image,0,0);
    picture=context.getImageData(0,0,canvas.width,canvas.height);
    choose(0);
    window.addEventListener("resize",()=>fit());
}
if(image.complete&&image.naturalWidth)setup();else image.onload=setup;
