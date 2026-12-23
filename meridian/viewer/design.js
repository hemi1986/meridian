"use strict";
const $=id=>document.getElementById(id);
const {plan,doc,roles,credits}=JSON.parse($("data").textContent);
const settings={shore:"Am See",valley:"Bergtal",glasshouse:"Gewächshaus",interior:"Innenraum","pump-room":"Maschinenhalle",archive:"Archiv",workshop:"Werkstatt"};
const slots={wood:"Holz",plaster:"Putz",paper:"Papier",roof:"Dach",moss:"Moos",leaf:"Blatt",soil:"Erde",stone:"Stein",water:"Wasser",frame:"Rahmen",paint:"Lack",clay:"Ton",metal:"Metall",leather:"Leder",sky:"Himmel"};
const methods={region:"Ausschnitt",nearest:"Farbannäherung",guide:"Regievorgabe",default:"Grundton"};
const modes={orbit:"Bogen",hold:"Stativ",approach:"Annäherung",depart:"Rückfahrt",cross:"Querfahrt",crane:"Hub"};
const issues={layout:"Standfläche prüfen.",measurement:"Maß prüfen.",lightning:"Blitzkanal prüfen.",no_subject_word:"Kein bekanntes Motiv erkannt. Ziel kontrollieren.",confirm_action:"Ablauf und Zeitpunkt der Bewegung prüfen.",performance_requires_asset:"Für eine Figur wird eine eigene Aufnahme oder ein Modell benötigt.",outside_setting:"Das Motiv passt nicht zum gewählten Ort.",unsupported_count:"Menge außerhalb des unterstützten Bereichs.",implicit_fallback:"Vorgeschlagenes Ziel prüfen."};
const sourceLabels={storyboard:"Storyboard",context:"Ausstattung",guide:"Regie",setting:"Ort",observation:"Bildstudie",support:"Unterbau",camera:"Kameraziel"};
function add(tag, box, text, cls){
    const node=document.createElement(tag);
    if(text!=null)node.textContent=String(text);
    if(cls)node.className=cls;
    box.append(node);
    return node;
}
const fmt=(x,n=1)=>Number(x).toLocaleString("de-DE",{maximumFractionDigits:n});
const pad=x=>String(x).padStart(2,"0");
const pc=x=>fmt(100*x,0)+" %";
const title=doc.title;
$("title").textContent=title;
document.title=title+" · Meridian";
$("context").textContent=settings[plan.setting]+"   /   "+(plan.staged?"Kameraplan geprüft":plan.failure?"Aufbau blockiert":"Vorentwurf");
for(const [v,k] of [[doc.shots.length,"Einstellungen"], [fmt(plan.frames/doc.fps,2)+" s",doc.fps+" Bilder/s"], [plan.stage?.objects??Object.keys(plan.objects).length,plan.staged?"Objekte":"Vorschläge"],[doc.studies.length,"Studien"]]){
    const cell=add("div",$("stats"));
    add("b",cell,v);
    add("span",cell,k);
}
$("map").hidden=!plan.staged;
$("preview").textContent=plan.views.length?
    "CPU-Vorschau · Stichproben aus der gebauten Geometrie mit Filmkameras und vereinfachtem Licht. Regen, Tiefenschärfe, Glas und Wind erst im Film."+
    (plan.skipped_views?" Für "+plan.skipped_views+" weitere Einstellungen liegt der Kameraplan vor.":""):
    (plan.failure?"Der Kameraplan ist noch offen.":"Vorschau ausgelassen.");
if(plan.failure||plan.analysis.review.length||plan.sightlines?.applied){
    $("review").hidden=false;
    add("b",$("review"),plan.failure?"Überarbeitung erforderlich":plan.sightlines?.applied?"Sicht korrigiert und überprüft":"Zur Sichtung");
    for(const move of plan.sightlines?.changes||[]){
        const ropes=move.field==="params.ribbons";
        const describe=values=>ropes?values.join(" · "):values.map(v=>fmt(v*100,2)+" cm").join(" / ");
        const place=ropes?"Befestigungen am Seil":"Position auf "+move.surface;
        add("p",$("review"),move.object+" · "+place+" · "+describe(move.before)+" → "+describe(move.after));
    }
    if(plan.failure){
        add("p",$("review"),plan.failure.message);
        const explanations={bounds:"Kamera außerhalb des Sets",safe_margin:"Randabstand zu klein",front_deg:"Blickwinkel zu steil",min_transmission:"Sicht durch Dunst oder Partikel zu gering",outside:"Ziel außerhalb des Bildes",left_of:"Falsche Reihenfolge im Bild",obscured_or_small:"Ziel zu klein oder verdeckt",travel_or_clearance:"Weg oder Abstand problematisch",focus_behind_camera:"Schärfepunkt hinter der Kamera"};
        for(const entry of plan.failure.report||[]){
            for(const [field,format] of [["landscape","Querformat"],["portrait","Hochformat"]]){
                const f=entry[field]?.failure;
                if(!f)continue;
                const at=f.frame==null?"":" · Setbild "+f.frame;
                const detail=f.reason==="occluded"?f.blocker+" verdeckt "+f.target:
                    [explanations[f.reason]||f.reason,f.target].filter(Boolean).join(" · ");
                add("p",$("review"),entry.shot+" · "+format+at+" · "+detail);
            }
        }
    }
    for(const entry of plan.analysis.review){
        add("p",$("review"),[entry.shot,entry.subject,issues[entry.issue]||entry.issue,entry.text].filter(Boolean).join(" · "));
    }
}
const views=new Map(plan.views.map(v=>[v.shot,v]));
const shots=doc.shots.map((s,i)=>({...s,id:plan.analysis.beats[i].shot}));
let current=0;
function select(buttons,idx){
    for(let i=0;i<buttons.length;i++)buttons[i].setAttribute("aria-pressed",i===idx?"true":"false");
    const {parentElement:p,offsetWidth:w}=buttons[idx];
    const d=buttons[idx].getBoundingClientRect().left-p.getBoundingClientRect().left;
    if(d<0||d+w>p.clientWidth)p.scrollLeft+=d-(p.clientWidth-w)/2;
}
function show(index){
    current=Math.min(shots.length-1,Math.max(0,index));
    const s=shots[current],v=views.get(s.id),lens=plan.lenses[s.id];
    $("zoom").hidden=!v;
    $("missing").hidden=!!v;
    if(v){
        $("image").src=$("zoom").href=v.file;
        $("image").alt="Kamerabild "+v.frame+" · "+lens.target;
    }else{
        $("missing").textContent="Für diese Einstellung gibt es kein Vorschaubild.";
    }
    $("take").textContent="Einstellung "+pad(current+1);
    $("time").textContent=s.frames.map(t=>fmt(t/doc.fps,3)).join(" – ")+" s";
    $("text").textContent=s.text;
    $("detail").replaceChildren();
    for(const [k,value] of [["Kameraziel",lens.target],["Bewegung",modes[lens.mode||"orbit"]],["Bildwinkel",fmt(lens.fov??39)+"°"],["Bildbereich",s.frames[0]+" – "+(s.frames[1]-1)],["Stichprobe",v?.frame]]){
        if(value==null)continue;
        add("dt",$("detail"),k);
        add("dd",$("detail"),value);
    }
    $("prev").disabled=current===0;
    $("next").disabled=current===shots.length-1;
    select($("strip").children,current);
}
shots.forEach((s,i)=>{
    const v=views.get(s.id),btn=add("button",$("strip"));
    if(v){
        const img=add("img",btn);
        img.alt="";
        img.src=v.file;
    }
    add("span",btn,pad(i+1)+"  ·  "+plan.targets[s.id]);
    btn.onclick=()=>show(i);
});
$("prev").onclick=()=>show(current-1);
$("next").onclick=()=>show(current+1);
document.addEventListener("keydown",e=>{
    if(e.ctrlKey||e.altKey||e.metaKey||e.target.tagName==="INPUT"||$("stage").getBoundingClientRect().bottom<0)return;
    if(e.key==="ArrowLeft"||e.key==="ArrowRight"){
        e.preventDefault();
        show(current+(e.key==="ArrowRight"?1:-1));
    }
});
show(0);


function mark(tag,attrs){
    const node=document.createElementNS("http://www.w3.org/2000/svg",tag);
    for(const [k,v] of Object.entries(attrs))node.setAttribute(k,k==="stroke"?v:v*1000);
    $("marks").append(node);
}
function inspect(i){
    const im=doc.studies[i],role=roles[im.id],credit=credits.find(c=>c.id===im.id);
    select($("gallery").children,i);
    $("original").href=$("source").src=im.file;
    $("source").alt=im.original;
    const size=plan.observations.find(o=>o.id===im.id&&o.upright_size)?.upright_size||im.size;
    $("role").textContent=role.role+"  /  "+size.join(" × ");
    $("filename").textContent=im.original;
    $("use").textContent=role.use;
    $("samples").replaceChildren();
    $("marks").replaceChildren();
    for(const o of plan.observations.filter(o=>o.id===im.id)){
        if(o.note)add("p",$("samples"),o.note);
        if(o.subjects.length)add("p",$("samples"),o.subjects.join("  ·  "),"mono");
        for(const m of o.samples){
            const [x,y,a,b]=m.rect;
            mark("rect",{x,y,width:a-x,height:b-y,stroke:"#ffc88c"});
            const row=add("div",$("samples"),null,"entry");
            add("i",row).style.backgroundColor="#"+m.sample;
            add("span",row,slots[m.slot]+"  #"+m.sample+" · "+pc(m.strength));
        }
        const line=([[x1,y1],[x2,y2]],stroke)=>mark("line",{x1,y1,x2,y2,stroke});
        for(const [key,p] of Object.entries(o.planes||{})){
            for(const points of p.grid)line(points,"#abe5fa7d");
            for(let j=0;j<4;j++)line([p.corners[j],p.corners[(j+1)%4]],"#8effc0");
            add("p",$("samples"),key+" · "+fmt(p.width_m,4)+" × "+fmt(p.height_m,4)+" m · "+(p.basis==="assumed"?"angenommen":"gemessen"),"mono");
            add("p",$("samples"),p.assumption);
            if(!p.checks.length)add("p",$("samples"),"Ohne unabhängiges Kontrollmaß.");
            if(p.layout){
                for(const op of ["pin","verify"])for(const [id,m] of Object.entries(p.layout[op])){
                    const [cx,cy]=m.center, pin=op==="pin",tone=pin?"#ffab69":"#eeb6fa";
                    mark("circle",{cx,cy,r:.009,stroke:tone});
                    if(m.axis){
                        line(m.axis,tone);
                        mark("circle",{cx:m.axis[1][0],cy:m.axis[1][1],r:.004,stroke:tone});
                    }
                    const [x,z]=m.at_m;
                    add("p",$("samples"),id+" · "+(pin?"Mitte":"Gegenprobe")+" auf "+p.layout.on+
                        " · X "+fmt(x,4)+" m  · Z "+fmt(z,4)+" m"+(m.axis?" · "+fmt(m.yaw_deg,2)+"°":""),"mono");
                    const check=plan.objects[id]?.placement?.checks.find(c=>c.source===im.id&&c.plane===key);
                    if(!pin&&check){
                        const [u,v]=check.reprojected;
                        mark("circle",{cx:u,cy:v,r:.0035,stroke:"#ffc88c"});
                        add("p",$("samples"),"Abstand "+fmt(1000*check.delta_m,2)+" mm · "+fmt(check.error_px,2)+" px"+
                            (m.axis?" · Drehung weicht um "+fmt(check.delta_deg,2)+"° ab":""));
                    }
                }
            }
            for(const check of p.checks){
                line(check.span,"#eeb6fa");
                add("p",$("samples"),"Kontrolle "+check.id+" · "+fmt(check.value_m,4)+" m · Abweichung "+fmt(check.delta_m*1000,2)+" mm"+(check.extrapolated?" · außerhalb":""));
            }
        }
        for(const m of o.measurements){
            const result=m.object+"."+m.field+" ≈ "+fmt(m.value_m,4)+" m (orange)";
            if(m.plane){
                add("p",$("samples"),result+" · "+m.plane+" · 1 px bis "+fmt(1000*m.shift_m,2)+" mm"+(m.extrapolated?" · außerhalb des Rechtecks":""),"mono");
            }else{
                line(m.baseline,"#8effc0");
                add("p",$("samples"),result+" · Bezugsmaß "+fmt(m.baseline_m,3)+" m (grün)","mono");
                add("p",$("samples"),m.assumption);
            }
            line(m.span,"#ffab69");
        }
    }
    const used=Object.entries(plan.palette).filter(([,p])=>p.source===im.id&&p.method==="nearest").map(([k])=>slots[k]);
    if(used.length)add("p",$("samples"),"Farbannäherung für "+used.join(", ")+".");
    $("credit").textContent=role.credit+" ";
    if(/^https?:\/\/[^\s]+$/i.test(credit?.url||"")){
        const a=add("a",$("credit"),"Quelle ↗");
        a.rel="noopener noreferrer";a.href=credit.url;a.target="_blank";
    }
}
$("refCount").textContent=plan.observations.length+" Beobachtungen";
$("refLink").hidden=$("studies").hidden=!doc.studies.length;
doc.studies.forEach((s,i)=>{
    const btn=add("button",$("gallery"));
    const img=add("img",btn);
    img.alt=s.original;
    img.loading="lazy";
    img.src=s.file;
    add("span",btn,pad(i+1)+"  "+roles[s.id].role);
    btn.onclick=()=>inspect(i);
});
if(doc.studies.length)inspect(Math.max(0,doc.studies.findIndex(m=>m.id===plan.observations[0]?.id)));
const cond=plan.analysis.condition;
for(const s of ["Alterung "+pc(cond.wear),"Bewuchs "+pc(cond.growth),"Nässe "+pc(cond.wet),cond.rain?"Regen":null,plan.weather?.wind?"Wind "+fmt(Math.hypot(...plan.weather.wind))+" m/s":null,...(plan.weather?.flashes||[]).map(v=>"Blitz bei "+fmt(v.at_s,3)+" s")]){
    if(s)add("span",$("conditions"),s);
}
for(const item of plan.lightning||[]){
    if(item.applied){
        const m=item.probes[0];
        add("span",$("conditions"),"Blitz sichtbar · "+m["16x9"].clear+" / "+m["9x16"].clear+" von "+m["16x9"].samples+" Punkten");
    }
}
for(const [k,c] of Object.entries(plan.palette)){
    const index=doc.studies.findIndex(m=>m.id===c.source);
    const chip=add(index<0?"div":"button",$("chips"),null,"chip");
    const bars=add("span",chip);
    for(const v of [c.base,c.sample,c.color]){
        const bar=add("i",bars);
        bar.style.backgroundColor="#"+v;
        bar.title="#"+v;
    }
    add("b",chip,slots[k]);
    add("small",chip,"#"+c.color);
    add("small",chip,methods[c.method]+(index<0?"":" · "+pad(index+1)));
    if(index>=0)chip.onclick=()=>{
        inspect(index);
        $("inspect").scrollIntoView({block:"center"});
    };
}
for(const [name,rec] of Object.entries(plan.objects)){
    const detail=add("details",$("inventory"));
    const row=add("summary",detail);
    for(const s of [name+(rec.count>1?" × "+rec.count:""),rec.asset,(sourceLabels[rec.source]||rec.source)+(rec.cues?" · "+rec.cues:""),rec.support]){
        add("span",row,s);
    }
    if(rec.mesh&&plan.props?.[name]){
        const item=plan.props[name], role=roles[rec.mesh];
        const dimensions=item.size_m.map(x=>fmt(x*100,2)).join(" × ");
        add("p",detail,dimensions+" cm · "+fmt(item.triangles,0)+" Dreiecke");
        if(item.anchors.length)add("p",detail,"Anker · "+item.anchors.join(" · "));
        add("p",detail,role.credit+" · "+role.rights+" · "+role.use);
        const link=add("a",detail,"Lokales Modell · "+rec.mesh+" ↗");
        link.href=item.file;
        link.download=item.file.split("/").pop();
    }
    if(rec.placement){
        const p=rec.placement,[x,z]=p.at_m;
        add("p",detail,(p.staged?"Auflage geprüft":"Vorgesehene Position")+" · "+p.on+" · X "+fmt(x,4)+" m · Z "+fmt(z,4)+" m"+
            (p.yaw_deg!=null?" · "+fmt(p.yaw_deg,2)+"°":"")+" · 1 px bis "+fmt(1000*p.shift_m,2)+" mm");
        for(const row of p.checks)add("p",detail,"Gegenprobe "+row.source+" · "+fmt(row.delta_m*1000,2)+" mm von "+fmt(row.tolerance_m*1000,2)+" mm"+
            (row.delta_deg!=null?" · "+fmt(row.delta_deg,2)+"° von "+fmt(row.tolerance_deg,2)+"°":""));
    }
    if(rec.foundation){
        const {contacts,extended,deepest}=rec.foundation;
        const text=contacts+" Auflagepunkte geprüft"+(extended?" · "+extended+" verlängert · bis "+fmt(deepest,3)+" m":"");
        add("p",detail,text);
    }
    if(rec.plot_shift){
        const [x,z]=rec.plot_shift;
        add("p",detail,"Terrasse verschoben · X "+fmt(x,3)+" m · Z "+fmt(z,3)+" m");
    }
    add("pre",detail,JSON.stringify(rec,null,2));
}
$("filter").oninput=()=>{
    const s=$("filter").value.trim().toLowerCase();
    for(const item of $("inventory").children)item.hidden=!item.textContent.toLowerCase().includes(s);
};
$("inventoryInfo").textContent="Namen und Rezeptversionen beziehen sich auf das gemeinsame Set. Eine Gruppe kann mehrere platzierte Objekte und viele geometrische Einzelteile enthalten.";
for(const [path,name] of [["Storyboard.md","Storyboard"],["Brief.html","Auftrag"],["references.yaml","Bildnachweis"],["guide.yaml","Regie"],["venue.yaml","Set"],["board.yaml","Kameras"],["design.json","Entscheidungen"],["shoot/Plan.html","Raumplan"],["shoot/production.yaml","Produktion"]]){
    if(!plan.staged&&path.startsWith("shoot/"))continue;
    add("a",$("links"),name+" ↗").href=path;
}
$("signature").textContent="Seed "+plan.seed+(plan.stage?"   /   "+fmt(plan.stage.triangles,0)+" Dreiecke   /   "+plan.stage.signature:"");
if(plan.staged&&plan.cameras_from_sha256){
    $("context").textContent=settings[plan.setting]+"   /   Gleiche Kamerafahrten in beiden Formaten";
    $("preview").textContent+=" Für alle "+fmt(plan.frames,0)+" Bilder stimmen Kameraposition, Ausrichtung, Bildwinkel, Schärfe und Belichtung mit der Vorlage überein.";
    add("a",$("links"),"Kameraprüfung ↗").href="shoot/stage.json";
}
