"use strict";
const $=id=>document.getElementById(id);
const {plan,doc,roles,credits}=JSON.parse($("data").textContent);
const settings={shore:"Am See",valley:"Bergtal",glasshouse:"Gewächshaus",interior:"Innenraum","pump-room":"Maschinenhalle",archive:"Archiv",workshop:"Werkstatt"};
const slots={wood:"Holz",plaster:"Putz",paper:"Papier",roof:"Dach",moss:"Moos",leaf:"Blatt",soil:"Erde",stone:"Stein",water:"Wasser",frame:"Rahmen",paint:"Lack",clay:"Ton",metal:"Metall",leather:"Leder",sky:"Himmel"};
const methods={region:"Ausschnitt",nearest:"Farbannäherung",guide:"Regievorgabe",default:"Grundton"};
const modes={orbit:"Bogen",hold:"Stativ",approach:"Annäherung",depart:"Rückfahrt",cross:"Querfahrt",crane:"Hub"};
const issues={prop_lighting:"Treffer der Lichtachse prüfen.",prop_neighbour:"Abstand und Anordnung prüfen.",conflicting_placement:"Widersprüchliche Positionen im Storyboard.",cyclic_placement:"Widersprüchliche Reihenfolge der Gegenstände.",layout:"Standfläche prüfen.",measurement:"Maß prüfen.",lightning:"Blitzkanal prüfen.",no_subject_word:"Kein bekanntes Motiv erkannt. Ziel kontrollieren.",confirm_action:"Ablauf und Zeitpunkt der Bewegung prüfen.",performance_requires_asset:"Für eine Figur wird eine eigene Aufnahme oder ein Modell benötigt.",outside_setting:"Das Motiv passt nicht zum gewählten Ort.",unsupported_count:"Menge außerhalb des unterstützten Bereichs.",implicit_fallback:"Vorgeschlagenes Ziel prüfen."};
Object.assign(issues,{
    fixed_condition:"Bedingungen des früheren Drehs.",
    fixed_detail:"Detailstufe des früheren Drehs.",
    fixed_object:"Unveränderte Ausstattung.",
    conflicting_composition:"Mehrere Bildpositionen im Text. Bitte den gewünschten Bildpunkt festlegen.",
    composition_subject:"Das erwähnte Motiv und das gewählte Kameraziel weichen voneinander ab.",
    room_visibility:"Anteil des Raumdetails oder Ausblick durch das Fenster prüfen.",
    unsupported_inscription:"Die Aufschrift passt nicht in den verfügbaren Zeichensatz oder auf das Etikett.",
    conflicting_inscriptions:"Verschiedene Aufschriften für dieselbe Mappe. Bitte eine Fassung angeben.",
    inscription_overridden:"Die Regie hat eine andere Aufschrift gewählt.",
    no_print_surface:"Für dieses Objekt ist keine Druckfläche eingerichtet.",
    print_visibility:"Bildrand, Sicht und Fokus der Aufschrift prüfen."
});
const reasons={unavailable:"Gemeinsame Ablage fehlt",different_supports:"Unterschiedliche Ablagen",multiple_items:"Mehrere Exemplare",ambiguous_lamp:"Mehrere Lampen",unlit:"Lampe ausgeschaltet",outside_beam_axis:"Lichtachse neben dem Ziel",missed_surface:"Lichtachse trifft die Hülle, verfehlt aber das Modell",above_light:"Motiv ragt bis zur Lichtquelle oder darüber",aim_not_down:"Lichtachse zeigt nicht auf die Ablage",no_light:"Kein direkter Beitrag",obstructed:"Direktes Licht überwiegend verdeckt",unchecked_motion:"Prüfe die bewegte Szene im Filmbild",off_target:"Wunschposition belegt oder außerhalb der Ablage"};
const sourceLabels={lit_by:"Lichtquelle",beside:"Nachbar",storyboard:"Storyboard",context:"Ausstattung",guide:"Regie",setting:"Ort",observation:"Bildstudie",support:"Unterbau",camera:"Kameraziel"};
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
        const explanations={screen_position:"Festgelegte Fahrt verfehlt die gewünschte Bildposition",bounds:"Kamera außerhalb des Sets",safe_margin:"Randabstand zu klein",front_deg:"Blickwinkel zu steil",min_transmission:"Sicht durch Dunst oder Partikel zu gering",outside:"Ziel außerhalb des Bildes",left_of:"Falsche Reihenfolge im Bild",obscured_or_small:"Ziel zu klein oder verdeckt",travel_or_clearance:"Weg oder Abstand problematisch",focus_behind_camera:"Schärfepunkt hinter der Kamera"};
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
        add("p",$("review"),[entry.shot,entry.subject||entry.object||entry.objects?.join(', '),issues[entry.issue]||entry.issue,reasons[entry.reason],entry.text,entry.cues?.join(" / ")].filter(Boolean).join(" · "));
    }
}
const views=new Map(plan.views.map(v=>[v.shot,v]));
const shots=doc.shots.map((s,i)=>({...s,id:plan.analysis.beats[i].shot}));
let current=0;
let vertical=false, gridVisible=true;
const positionText=uv=>uv.map(x=>fmt(x*100,1)+" %").join(" · ");
function positionOverlay(sample,track,tall,span){
    const grid=$("reticle");
    grid.replaceChildren();
    grid.toggleAttribute("hidden",(!sample&&!span)||!gridVisible);
    if((!sample&&!span)||!gridVisible)return;
    const w=tall?900:1600,h=tall?1600:900;
    grid.setAttribute("viewBox","0 0 "+w+" "+h);
    grid.setAttribute("preserveAspectRatio","none");
    const shape=(tag,attrs)=>{
        const el=document.createElementNS("http://www.w3.org/2000/svg",tag);
        for(const [name,value] of Object.entries(attrs))el.setAttribute(name,value);
        grid.append(el);
    };
    for(const t of [1/3,2/3]){
        shape("line",{x1:w*t,y1:0,x2:w*t,y2:h});
        shape("line",{x1:0,y1:h*t,x2:w,y2:h*t});
    }
    if(span){
        const [[x1,y1],[x2,y2]]=span.uv;
        shape("line",{class:"extent",x1:w*x1,y1:h*y1,x2:w*x2,y2:h*y2});
        for(const [u,v] of span.uv)shape("circle",{class:"extent",cx:w*u,cy:h*v,r:10});
    }
    if(!sample)return;
    const [x,y]=sample.uv;
    if(track.to){
        const [a,b]=track.at,[c,d]=track.to;
        shape("line",{class:"trail",x1:a*w,y1:b*h,x2:c*w,y2:d*h});
        shape("circle",{cx:a*w,cy:b*h,r:7});
        shape("circle",{class:"pin",cx:c*w,cy:d*h,r:7});
    }
    shape("circle",{cx:x*w,cy:y*h,r:23});
    shape("circle",{class:"pin",cx:x*w,cy:y*h,r:5});
}
function screenReadout(shot,key,proof,sample){
    const record=plan.analysis.composition_cues?.[shot]?.[key],screen=proof?.screen||record?.screen;
    if(!screen)return;
    const row=(title,value)=>{
        add("dt",$("detail"),title);
        return add("dd",$("detail"),value);
    };
    const source=record?.source;
    const cell=row("Bildposition",sourceLabels[source]||(source==="center"?"Bildmitte":"Kameraplan"));
    if(record?.marks){
        cell.replaceChildren();
        const seen=new Set();
        for(const m of record.marks){
            const i=doc.studies.findIndex(im=>im.id===m.id);
            if(i<0||seen.has(i))continue;
            seen.add(i);
            if(seen.size>1)cell.append(" · ");
            const link=add("a",cell,"Studie "+(i+1)+" ↘");
            link.href="#studies";
            link.onclick=()=>inspect(i);
        }
    }
    if(screen.to){
        row("Start",positionText(screen.at));
        row("Ende",positionText(screen.to));
    }
    row(screen.basis==="anchor"?"Anker X / Y":"Ziel X / Y",positionText(sample?.uv||screen.at));
    if(proof)row("Geprüft",proof.frames+" Bildpositionen");
}
function select(buttons,idx){
    for(let i=0;i<buttons.length;i++)buttons[i].setAttribute("aria-pressed",i===idx?"true":"false");
    const {parentElement:p,offsetWidth:w}=buttons[idx];
    const d=buttons[idx].getBoundingClientRect().left-p.getBoundingClientRect().left;
    if(d<0||d+w>p.clientWidth)p.scrollLeft+=d-(p.clientWidth-w)/2;
}
function show(index){
    current=Math.min(shots.length-1,Math.max(0,index));
    const s=shots[current],v=views.get(s.id),lens=plan.lenses[s.id];
    const tall=vertical&&!!v?.portrait,key=tall?"portrait":"landscape",picture=tall?v.portrait:v;
    const proof=plan.composition_checks?.[s.id]?.[key];
    const sample=proof?.samples.find(point=>point.frame===v?.frame);
    const span=plan.span_checks?.[s.id]?.[key],line=span?.frame===v?.frame?span:null,marked=!!(sample||line);
    $("formats").hidden=!v?.portrait;
    $("wide").setAttribute("aria-pressed",String(!tall));
    $("tall").setAttribute("aria-pressed",String(tall));
    $("thirds").disabled=!marked;
    $("thirds").setAttribute("aria-pressed",String(marked&&gridVisible));
    $("screen").classList.toggle("vertical",tall);
    positionOverlay(sample,proof?.screen,tall,line);
    $("zoom").hidden=!v;
    $("missing").hidden=!!v;
    if(v){
        $("image").src=$("zoom").href=picture.file;
        $("image").alt="Kamerabild "+v.frame+" · "+lens.target+" · "+(tall?"Hochformat":"Querformat");
    }else{
        $("missing").textContent="Für diese Einstellung gibt es kein Vorschaubild.";
    }
    $("take").textContent="Einstellung "+pad(current+1);
    const format=tall?"9x16":"16x9";
    if(plan.staged)$("map").href="shoot/Plan.html#view-"+(v?.frame??s.frames[0])+"-"+format;
    $("shotLink").href="#"+s.id+"-"+format;
    $("time").textContent=s.frames.map(t=>fmt(t/doc.fps,3)).join(" – ")+" s";
    $("text").textContent=s.text;
    $("detail").replaceChildren();
    for(const [k,value] of [["Kameraziel",lens.target],["Bewegung",modes[lens.mode||"orbit"]],["Bildwinkel",fmt(sample?.fov??picture?.fov??lens.fov??39)+"°"],["Bildbereich",s.frames[0]+" – "+(s.frames[1]-1)],["Stichprobe",v?.frame]]){
        if(value==null)continue;
        add("dt",$("detail"),k);
        add("dd",$("detail"),value);
    }
    screenReadout(s.id,key,proof,sample);
    if(span){
        add("dt",$("detail"),"Messstrecke");
        const cell=add("dd",$("detail"),fmt(span.actual*100,2)+" % der Bildbreite · ");
        const link=add("a",cell,"Bild "+span.frame+" ↗");
        link.href="shoot/Plan.html#view-"+span.frame+"-"+format;
        add("dt",$("detail"),"Messpunkte");
        add("dd",$("detail"),span.anchors.join(" – "));
        if(span.lens_trials?.length>1){
            add("dt",$("detail"),"Objektivwahl");
            add("dd",$("detail"),span.lens_trials.map(t=>fmt(t.fov_deg,1)+"°").join(" → "));
        }
    }
    const room=plan.room_checks?.[s.id];
    if(room){
        const names={shelves:"Regalwand",index:"Katalogfach",left_window:"Linkes Fenster",right_window:"Rechtes Fenster",entrance:"Eingangstür"};
        add("dt",$("detail"),"Sichtprobe");
        add("dd",$("detail"),(names[room.target]||room.target)+" · "+room.landscape.rays_per_frame+" Strahlen je Bild");
        for(const [key,label] of [["landscape","Querformat"],["portrait","Hochformat"]]){
            const a=room[key],n=x=>fmt(100*x,1)+" %";
            const street=a.court_minimum==null?"":" · mindestens "+n(a.court_minimum)+" bis zum Hof";
            const first=a.first_failures?" · ab Bild "+Math.min(...Object.values(a.first_failures))+" prüfen":"";
            add("dt",$("detail"),label);
            add("dd",$("detail"),a.frames+" Bilder · Minimum "+n(a.minimum)+" bei Bild "+a.weakest+street+first);
        }
    }
    const mark=plan.print_checks?.[s.id];
    if(mark){
        add("dt",$("detail"),"Aufschrift");
        add("dd",$("detail"),mark.inscription);
        for(const [key,label] of [["landscape","Querformat"],["portrait","Hochformat"]]){
            const a=mark[key], flags=Object.keys(a.first_failures);
            const names={small_print:"Schrift klein",cropped:"Bildrand",occluded:"verdeckt",defocus:"Unschärfe",orientation:"Ausrichtung"};
            const first=flags.length?" · "+flags.map(f=>names[f]+" ab Bild "+a.first_failures[f]).join(", "):"";
            const size=a.size_px.join(" × ")+", "+a.frames+" Bilder";
            add("dt",$("detail"),label);
            add("dd",$("detail"),size+" · min. "+fmt(a.cap_px,1)+" px Versalhöhe · "+fmt(a.obscured*100,1)+" % verdeckt"+first);
        }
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
$("wide").onclick=()=>{vertical=false;show(current)};
$("tall").onclick=()=>{vertical=true;show(current)};
$("thirds").onclick=()=>{gridVisible=!gridVisible;show(current)};
$("prev").onclick=()=>show(current-1);
$("next").onclick=()=>show(current+1);
document.addEventListener("keydown",e=>{
    if(e.ctrlKey||e.altKey||e.metaKey||e.target.tagName==="INPUT"||$("stage").getBoundingClientRect().bottom<0)return;
    if(e.key==="ArrowLeft"||e.key==="ArrowRight"){
        e.preventDefault();
        show(current+(e.key==="ArrowRight"?1:-1));
    }
});
function openShot(){
    const match=/^#(shot-\d{3})-(16x9|9x16)$/.exec(location.hash);
    if(!match)return false;
    const i=shots.findIndex(s=>s.id===match[1]);
    if(i<0)return false;
    vertical=match[2]==="9x16";
    show(i);
    $("stage").scrollIntoView({block:"start"});
    return true;
}
addEventListener("hashchange",openShot);
if(!openShot())show(0);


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
        for(const m of o.screens||[]){
            const [cx,cy]=m.point;
            mark("circle",{cx,cy,r:.014,stroke:"#ffc88c"});
            mark("circle",{cx,cy,r:.003,stroke:"#ffc88c"});
            const edge={start:"Start",end:"Ende",both:"Durchgehend"}[m.edge];
            const index=shots.findIndex(t=>t.id===m.shot);
            const name=pad(index+1)+" · "+(m.format==="portrait"?"9:16":"16:9")+" · "+edge;
            const btn=add("button",$("samples"),name+" · "+m.target+" ↗","positionSource");
            add("p",$("samples"),"Ab links oben · "+positionText(m.point),"mono");
            if(m.span){
                const [[x1,y1],[x2,y2]]=m.span.points,stroke="#8effc0";
                mark("line",{x1,y1,x2,y2,stroke});
                for(const [cx,cy] of m.span.points)mark("circle",{cx,cy,r:.008,stroke});
                const width=Math.hypot(x1-x2,(y1-y2)*size[1]/size[0]);
                add("p",$("samples"),m.span.anchors.join(" – ")+" · "+fmt(width*100,2)+" % der Bildbreite","mono");
            }
            btn.onclick=()=>{
                vertical=m.format==="portrait";
                show(index);
                $("stage").scrollIntoView({block:"start"});
            };
        }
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
if(plan.architecture){
    const block=plan.architecture,room=block.hall;
    const inside=add("details",$("inventory")),row=add("summary",inside);
    for(const text of ["Lesesaal",room.asset,"Raumhülle",block.size_m.map(x=>fmt(x,2)).join(" × ")+" m"])add("span",row,text);
    add("p",inside,"Zielwert für die Regalbelegung "+pc(room.fill)+" · "+(room.windows?"Sprossenfenster":"Geschlossene Wände")+" · Regalleuchten "+(room.lamps?"an":"aus"));
    if(plan.room_checks)add("p",inside,"Die Sichtprobe zählt in jedem Bild die ersten Treffer im angefragten Bereich. Bei Fenstern zählt der freie Durchblick. Glas, Licht und Schärfe bitte im Filmbild prüfen.");
    add("pre",inside,JSON.stringify(room,null,2));
    for(const [key,record] of Object.entries(block.exterior)){
        const part=add("details",$("inventory")),head=add("summary",part);
        for(const cell of [key,record.asset,"Blick in den Hof",fmt(record.params.distance,2)+" m"])add("span",head,cell);
        add("pre",part,JSON.stringify(record,null,2));
    }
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
if(plan.set_proof)add("a",$("links"),"Modellnachweis ↗").href="set-proof.json";
if(plan.staged&&plan.reused_set?.verified){
    const ref=plan.reused_set;
    $("context").textContent=settings[plan.setting]+"   /   Drehort bestätigt";
    $("preview").textContent+=" Die "+fmt(ref.objects,0)+" Objekte, ihre Standorte und das Licht stimmen mit „"+ref.title+"“ überein.";
    if(ref.model_check){
        const check=ref.model_check;
        $("preview").textContent+=" Für "+fmt(check.models,0)+" Modelle und "+fmt(check.anchors,0)+" Bezugspunkte stimmen die Daten mit dem früheren Modellnachweis überein.";
    }
    add("a",$("links"),"Setprüfung ↗").href="shoot/stage.json";
}

// Support-local envelopes come from the assembled meshes, independent of the camera.
function supportPlans(){
    const links=[];
    const supports=Object.entries(plan.tabletops||{});
    if(plan.floor_plan)supports.push(["floor",plan.floor_plan]);
    for(const [name,deck] of supports){
        for(const [key,row] of Object.entries(deck.items)){
            if(row.light||row.neighbour)links.push({name,deck,key,row});
        }
    }
    if(!links.length)return;
    const plot=$("bird"),info=$("comparison");
    $("surface").hidden=$("surfaceLink").hidden=false;
    const green="#abd5bd",amber="#f1be87",line="#4a6155";
    const labels=new Map(Object.entries({floor:"Raum",stool:"Hocker",crate:"Kiste",suitcase:"Koffer",table:"Tisch",mug:"Tasse",lamp:"Lampe",ledger:"Buch",dossier:"Akte",pencil:"Bleistift",crock:"Schale",jar:"Gefäß",pot:"Topf",bottle:"Flasche",drawers:"Schubladenschrank",oil:"Ölkanne",tools:"Werkzeug",paper:"Zeitung"}));
    function tag(key){
        if(key==="ledger"&&plan.objects[key]?.params?.count!==1)return "Bücher";
        return labels.get(key)||key;
    }
    const mm=x=>fmt(x*1000,1)+" mm";
    function svg(tag,attrs){
        const el=document.createElementNS("http://www.w3.org/2000/svg",tag);
        for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
        plot.append(el);
        return el;
    }
    const box=r=>[r.lower_m[0],r.lower_m[2],r.upper_m[0],r.upper_m[2]];
    const rect=([x,y,a,b],fill,stroke,attrs={})=>svg("rect",{x,y,width:a-x,height:b-y,fill,stroke,...attrs});
    const edge=(x,y,a,b,stroke,attrs={})=>svg("line",{x1:x,y1:y,x2:a,y2:b,stroke,...attrs});
    let chosen=0,zoom=false;
    function inspectPair(i){
        chosen=i;
        for(const [n,b] of Array.from($("pairs").children).entries())b.setAttribute("aria-pressed",n===i);
        const {key,row,name,deck}=links[i],light=row.light,near=row.neighbour;
        const source=light?.source||near.other,anchor=deck.items[source];
        const intent=plan.analysis.placement_cues?.[key];
        const [w,d]=deck.size_m,margin=deck.gap_m;
        const [x0,z0,x1,z1]=box(row),[u0,v0,u1,v1]=box(anchor);
        const [ax,az]=anchor.center_m,[tx,tz]=row.center_m;
        let x=-w/2,y=-d/2,width=w,height=d;
        if(zoom){
            const pad=0.07*Math.max(x1-x0,z1-z0,u1-u0,v1-v0);
            x=Math.min(x0,u0)-pad;y=Math.min(z0,v0)-pad;
            width=Math.max(x1,u1)+pad-x;height=Math.max(z1,v1)+pad-y;
        }
        const stroke=Math.max(width,height)/124;
        plot.replaceChildren();info.replaceChildren();
        const place=({front:" vor ",back:" hinter ",left:" links von ",right:" rechts von "})[near?.side]||" neben ";
        const description=light?tag(key)+" im Lampenlicht":tag(key)+place+tag(source);
        $("diagramGuide").textContent="Die Rechtecke zeigen den Platzbedarf der gedrehten Modelle. Vorn ist im Plan unten (+Z), rechts ist +X. Die Richtungen beziehen sich auf "+(deck===plan.floor_plan?"den Raum.":"die Ablage.")+
            (light?" Die gestrichelte Kontur schließt den Schirm ein. Das Kreuz zeigt die Lichtachse auf Höhe der Oberkante.":"")+
            (light?.probe?" Die Punkte zeigen die Lichtprobe über der Mitte der Grundfläche.":"");
        plot.setAttribute("viewBox",[x-stroke,y-stroke,width+2*stroke,height+2*stroke].join(" "));
        plot.setAttribute("aria-label",description);
        plot.style.aspectRatio=(width+2*stroke)+" / "+(height+2*stroke);
        rect([-w/2,-d/2,w/2,d/2],"#121e19",line);
        rect([-w/2+margin,-d/2+margin,w/2-margin,d/2-margin],"none",line,{"stroke-dasharray":"2 5"});
        for(const r of deck.keep_clear_m)rect(r,"#302a23","#865a37");
        for(const [k,r] of Object.entries(deck.items)){
            if(k!==source&&k!==key)rect(box(r),"#202e27",line);
        }
        rect(box(anchor),light?"none":"#473829",amber,{"stroke-dasharray":light?"5 4":"none"});
        if(light){
            const [[a,b],[c,e]]=light.obstacle_m;
            rect([a,b,c,e],"#473829",amber);
        }
        rect(box(row),"#274538",green,{"stroke-width":1.6});
        if(light){
            const [px,pz]=light.axis_m;
            const grid=light.probe?.grid||[],peak=Math.max(1e-8,...grid.flat());
            const span=Math.min(x1-x0,z1-z0)*0.043;
            grid.forEach((cols,j)=>cols.forEach((val,k)=>{
                const cx=tx+(x1-x0)*0.6*((k+.5)/cols.length-.5);
                const cy=tz+(z1-z0)*0.6*((j+.5)/grid.length-.5);
                svg("circle",{cx,cy,r:span,fill:amber,opacity:.08+.92*val/peak});
            }));
            if(light.overhang)rect(box(anchor),"none",amber,{"stroke-dasharray":"5 4"});
            const [ox,,oz]=light.probe?.emitter_m||[ax,0,az];
            edge(ox,oz,px,pz,amber,{"stroke-dasharray":"3 4"});
            svg("circle",{cx:px,cy:pz,r:stroke*1.35,fill:"none",stroke:"#fff"});
            edge(px-2*stroke,pz,px+2*stroke,pz,"#fff");
            edge(px,pz-2*stroke,px,pz+2*stroke,"#fff");
        }else{
            // The shortest distance between the two envelope rectangles matches the numeric gap.
            function closest(a,b,c,d){
                if(b<c)return [b,c];
                if(d<a)return [a,d];
                const middle=.5*(Math.max(a,c)+Math.min(b,d));
                return [middle,middle];
            }
            const [sx,ex]=closest(u0,u1,x0,x1),[sz,ez]=closest(v0,v1,z0,z1);
            edge(sx,sz,ex,ez,"#fff",{"stroke-dasharray":"3 3"});
            for(const [cx,cy]of [[sx,sz],[ex,ez]])svg("circle",{cx,cy,r:stroke*.64,fill:"#fff"});
        }
        $("deckTitle").textContent=tag(name)+" · "+fmt(w*100,1)+" × "+fmt(d*100,1)+" cm";
        $("enlarge").setAttribute("aria-pressed",zoom);
        $("enlarge").textContent=zoom?(deck===plan.floor_plan?"Ganzer Raum":"Ganze Ablage"):"Ausschnitt";
        $("unit").textContent="X →    Z ↓   ·   "+fmt(width*100,1)+" cm Breite";
        add("p",info,intent?.basis==="guide"?"Regievorgabe":intent?.basis==="context"?"Ausstattung":"Storyboard","label");
        add("h3",info,description);
        const dl=add("dl",info);
        const pair=(k,v)=>{add("dt",dl,k);add("dd",dl,v)};
        pair("Grün",key);pair("Ocker",source);
        if(light){
            pair("Achse bis Mitte",mm(light.offset_m));
            if(light.axis_hit)pair("Erster Treffer",light.axis_hit.object?tag(light.axis_hit.object):"keiner");
            pair("Abstand",mm(light.clearance_m));
            if(light.probe){
                pair("Freie Strahlen",light.probe.clear_rays+" / "+light.probe.rays);
                if(light.probe.visibility!=null)pair("Lichtanteil",pc(light.probe.visibility));
            }
            add("p",info,light.probe?"Die Helligkeit der Punkte ist auf das Maximum dieser Messung normiert. Der Lichtanteil vergleicht den direkten Beitrag mit freier Sicht auf die Lampe.":"Für dieses Set liegt nur eine geometrische Prüfung vor.","caption");
        }else{
            pair("Seite",({right:"rechts",left:"links",front:"vorn",back:"hinten"})[near.side]||"versetzt");
            pair("Abstand",mm(near.gap_m));
            pair("Abweichung",mm(near.error_m));
            add("p",info,near.matched?"Die beiden Modelle stehen im vorgesehenen Abstand mit höchstens 4 cm Versatz.":"Prüfe feste Positionen, verfügbaren Platz und weitere Gegenstände.","caption");
        }
        const index=shots.findIndex(t=>intent?.shots.includes(t.id));
        if(index!==-1){
            const a=add("a",info,"Einstellung "+pad(index+1)+" ansehen ↑");
            a.href="#shots";a.onclick=()=>show(index);
        }
    }
    links.forEach(({key,row},i)=>{
        const title=tag(key)+" · "+(row.light?"Licht":"Abstand");
        add("button",$("pairs"),title).onclick=()=>inspectPair(i);
    });
    $("enlarge").onclick=()=>{zoom=!zoom;inspectPair(chosen)};
    inspectPair(0);
}
supportPlans();
