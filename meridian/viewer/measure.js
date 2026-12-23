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
function locationOnSurface(point){
    const [u,v]=project(desk.image_to_unit,point),layout=desk.layout;
    const a=(layout?.yaw_deg||0)*Math.PI/180, [x,z]=layout?.origin_m||[0,0];
    const dx=(u-.5)*desk.width_m,dz=(v-.5)*desk.height_m;
    return [x+dx*Math.cos(a)+dz*Math.sin(a),z-dx*Math.sin(a)+dz*Math.cos(a)];
}
function contact(center,axis,ink,primary,label){
    const [u,v]=flat?rectified(center):center;
    // The overlay stretches to the photo. Keep point radii and arrowheads in
    // screen pixels so the direction is legible on a phone and after zooming.
    const w=surface.clientWidth||1,h=surface.clientHeight||1;
    const group=document.createElementNS("http://www.w3.org/2000/svg","g");
    group.setAttribute("transform","scale("+(1000/w)+" "+(1000/h)+")");
    const glyph=(kind,attrs,fill)=>{
        const node=document.createElementNS("http://www.w3.org/2000/svg",kind);
        for(const [k,value] of Object.entries(attrs))node.setAttribute(k,value);
        node.style.fill=fill;group.append(node);
        return node;
    };
    glyph("circle",{cx:u*w,cy:v*h,r:primary?6:3,stroke:ink,"stroke-width":primary?2.5:1.75},"#06181ac7");
    if(axis){
        line(axis,ink,primary?2.6:1.6,!primary,false);
        const [[x,y],[a,b]]=flat?axis.map(rectified):axis;
        const angle=Math.atan2((b-y)*h,(a-x)*w)*180/Math.PI;
        glyph("path",{d:"M4,0 L-7,5 L-5,0 L-7,-5 Z",transform:"translate("+a*w+" "+b*h+") rotate("+angle+")",stroke:"#0b171a","stroke-width":.9},ink);
    }
    if(label){
        const x=Math.max(24,Math.min(w-24,u*w));
        const tag=glyph("text",{x,y:v*h<35?v*h+29:v*h-18,"text-anchor":x<w*.2?"start":x>w*.8?"end":"middle",
            "font-size":13,"font-weight":600,stroke:"#06181a","stroke-width":3,"paint-order":"stroke"},ink);
        tag.textContent=label;
    }
    marks.append(group);
}
function overlay(){
    marks.replaceChildren();
    if(layers){
        if(desk){
            for(const segment of desk.grid)line(segment,"#cbf3f681",1);
            const c=desk.corners;
            c.forEach((v,i)=>line([v,c[(i+1)%4]],colours.edge,2,false,true));
            for(const check of desk.checks)line(check.span,colours.test,2,true,true);
            if(desk.layout){
                for(const key of ["pin","verify"])for(const mark of Object.values(desk.layout[key])){
                    if(mark!==active.contact)contact(mark.center,mark.axis,key==="pin"?colours.line:colours.test,false);
                }
                if(active.contact)contact(active.contact.center,active.contact.axis,active.pin?colours.line:colours.test,true,active.key);
            }
        }else if(active.m)line(active.m.baseline,colours.edge,2,false,true);
        if(active.m)line(active.m.span,colours.line,3,false,true);
    }
    if(probes.length){
        if($("tool").value==="pose"){
            contact(probes[0],probes.length===3?probes.slice(1):null,colours.extra,true);
            if(probes.length===2)contact(probes[1],null,colours.extra,false);
        }else line([probes[0],probes.at(-1)],colours.extra,2,true,true);
    }
}


function result(){
    for(const id of ["readout","basis","checks"])$(id).replaceChildren();
    const m=active.m,mark=active.contact;
    if(mark){
        const [x,z]=mark.at_m;
        text("readout",active.key,"","h3");
        text("readout","X "+metres(x)+"  ·  Z "+metres(z),"stat");
        text("readout",mark.axis?fmt(mark.yaw_deg,2)+"°":"Mittelpunkt",mark.axis?"value":"hint");
        text("readout","1 px Versatz  ·  bis "+mm(mark.shift_m)+(mark.axis?" und "+fmt(mark.turn_deg,2)+"°":""),"hint");
        if(active.pin)text("readout",mark.axis?"Position für den Setbau. Der Pfeil zeigt entlang der positiven X-Achse des Modells.":"Position für den Setbau. Die Regie legt die Drehung fest.","hint");
        else text("readout","Gegenprobe beim Setbau · Toleranz "+mm(mark.tolerance_m)+(mark.axis?" und "+fmt(mark.tolerance_deg,2)+"°":""),"stat");
        if(!mark.ok)for(const error of mark.errors)text("readout",error,"alert");
    }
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
        text("basis",active.plane+(desk.layout?" · "+desk.layout.on:""),"","h3");
        if(desk.layout?.match_top)text("basis","Die Regie übernimmt Breite und Tiefe der Platte.");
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
    const placing=$("tool").value==="pose";
    const clean=p=>p.map(x=>+x.toFixed(8));
    if(placing){
        message="Markiere die Mitte der Standfläche. Für die Drehung folgen zwei Punkte entlang der positiven X-Achse des Objekts.";
        if(probes.length){
            const pose={center:clean(probes[0])};
            const [x,z]=locationOnSurface(probes[0]);
            message=(desk.layout?desk.layout.on:"Ab Rechteckmitte")+" · X "+metres(x)+" · Z "+metres(z);
            if(probes.length===1)message+=" · Optional Anfang der Achse wählen.";
            if(probes.length===2)message+=" · Ende in Richtung +X wählen.";
            if(probes.length===3){
                const axis=probes.slice(1),[[ax,az],[bx,bz]]=axis.map(locationOnSurface);
                const [w,h]=report.upright_size;
                if(Math.hypot((axis[0][0]-axis[1][0])*w,(axis[0][1]-axis[1][1])*h)<3){
                    message+=" · Achse zu kurz. Wähle den Endpunkt neu.";
                    probes.pop();
                }else{
                    pose.axis=axis.map(clean);
                    message+=" · "+fmt(Math.atan2(az-bz,bx-ax)*180/Math.PI,2)+"°";
                }
            }
            if(probes.some(p=>outside(project(desk.image_to_unit,p)))){
                message+=" · Außerhalb des Rechtecks. Markierung wiederholen.";
            }else if(probes.length!==2){
                $("span").value=JSON.stringify(pose);
                $("span").hidden=false;
            }
        }
    }else{
        if(probes.length===1)message="Wähle das Ende der Strecke.";
        if(probes.length===2){
            const [a,b]=probes.map(p=>project(desk.image_to_unit,p));
            const length=Math.hypot((b[0]-a[0])*desk.width_m,(b[1]-a[1])*desk.height_m);
            const outer=outside(a)||outside(b);
            message="Hilfslinie · "+metres(length)+(outer?" · außerhalb des Rechtecks":"")+" · Neue Strecke mit einem Klick beginnen.";
            $("span").value='"span": '+JSON.stringify(probes.map(clean));
            $("span").hidden=false;
        }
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
    const placement=report.observations.some(o=>Object.values(o.planes).some(p=>p.layout));
    $("status").textContent=report.ok?(placement?"Bild geprüft":"Vorgaben erfüllt"):"Prüfung offen";
    if(!report.ok)$("status").classList.add("alert");
    for(const o of report.observations){
        for(const m of o.measurements){
            const p=o.planes[m.plane];
            if(p)measured.add(p);
            actions.push({m,p,plane:m.plane,label:m.object+"."+m.field});
        }
        for(const [plane,p] of Object.entries(o.planes)){
            if(p.layout){
                for(const op of ["pin","verify"])for(const [key,mark] of Object.entries(p.layout[op])){
                    actions.push({p,plane,key,contact:mark,pin:op==="pin",label:key+" · "+(op==="pin"?"Platzierung":"Gegenprobe")});
                }
            }else if(!measured.has(p))actions.push({p,plane,label:plane+" · Kontrolle"});
        }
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
    $("tool").onchange=$("clear").onclick=()=>{probes=[];ruler()};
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
        if(probes.length===($("tool").value==="pose"?3:2))probes=[];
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
