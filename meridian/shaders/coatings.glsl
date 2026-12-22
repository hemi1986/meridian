// Registered to the rigid part in metres. Slot numbers follow finishes.py.
// UV.x stores normal curvature (positive on a crown, negative in a return).
// UV.y is a single seeded phase for the whole casting. No world-space masks.
const int LACQUER=184, PORCELAIN=185, BRIGHTWORK=186, VULCANIZED=187;
const int CARDSTOCK=188, TINPLATE=189, HARDWOOD=190, PRESSED=191;

float edgeBand(float field,float lo,float hi,float aa){
    return smoothstep(lo-aa,hi+aa,field);
}

// Fine dried spray and larger irregular road droplets. Use separate scales
// with an area filter so thin edges do not sparkle between shutter samples.
float sprayResidue(vec2 panel, float pitch, float px, float mottle){
    vec2 g=panel/pitch;
    vec2 id=floor(g);
    vec2 offset=vec2(hash2(id+7.13),hash2(id+45.79));
    float size=hash2(id+11.41);
    vec2 d=fract(g)-(.21+.58*offset);
    d.x+=d.y*(.72*offset.x-.36);
    d.y*=.61+.82*offset.y;
    float r=(.027+.138*size*size)*(.81+.44*mottle);
    float aa=max(.003,.58*px/pitch);
    float drop=(1.-smoothstep(r-aa,r+aa,length(d)))*min(1.,sq(r/aa));
    return drop*smoothstep(.15,.83,hash2(id+13.573)+.21*mottle);
}

// A baked coverage field and a signed wheel coordinate live in this
// surface's own UV lanes. The broad stains enter the GI through vertex
// colour. The top film, tiny aggregate and contact gloss are view dependent.
const int SEALER=192;

void sealedFloor(inout vec3 base, inout vec3 normal, inout float rough,
                 inout float metal, inout vec2 micro, inout float patina,
                 inout float occlusion, inout float clearLayer){
    vec2 x=localPoint.xz;
    float px=max(1.e-6,max(length(dFdx(x)),length(dFdy(x))));
    vec4 dust=texture(randomMap,x*.181+.243);
    vec4 aggregate=texture(randomMap,x*1.824+.704);
    vec4 grit=texture(randomMap,x*7.731+.439);
    vec4 wipe=texture(randomMap,vec2(x.x+.007*dust.r,x.y)*vec2(4.13,.221));
    Stock lime=stockAt(localPoint*2.821+.216,vec3(0.,1.,0.));
    Stock sand=stockAt(localPoint*12.33+.573,vec3(0.,1.,0.));
    float speck=.57*aggregate.a+.43*sand.corrosion;
    float hole=edgeBand(speck+.154*sand.scar,.694,.781,min(px*11.,.09));
    float drag=(wipe.r-.5)*.24;
    float stamp=sat(uv.x*1.184+.51*(dust.x-.5)+.39*(speck-.5)+drag);
    float halo=smoothstep(.132,.541,stamp);
    float centre=smoothstep(.552,.88,stamp);
    float fresh=smoothstep(.723,.936,stamp+.25*(lime.corrosion-.5));
    float u=uv.y+.039*(aggregate.x-.5)+.012*(dust.r-.5);
    float footprint=fwidth(u);
    float side=abs(u);
    float shoulder=1.-smoothstep(.397-footprint,.514+footprint,side);
    float rib=abs(fract(u*4.85+.053*wipe.z)-.5);
    float grooves=smoothstep(.032,.132+footprint,rib);
    float pitch=21.76;
    float tread=abs(fract((x.y+side*.049+.002*aggregate.y)*pitch)-.5);
    float bars=smoothstep(.036,.146+px*pitch,tread);
    float rubber=shoulder*(.237+.763*bars*grooves)*smoothstep(.131,.742,.51*wipe.r+.49*dust.a+drag);
    float edgeWear=smoothstep(.665,.868,.66*lime.corrosion+.34*speck+.21*lime.scar);
    float abrasion=sat(.78*rubber+.23*edgeWear+.42*wipe.a*shoulder);
    // Closed saw joints. Oily edges are first to lose their gloss.
    vec2 cut=abs(fract((x+vec2(.182,.621))/2.59+.5)-.5)*2.59;
    float joint=1.-smoothstep(.0007,.0034+px,min(cut.x,cut.y));
    joint*=min(1.,.004/px);
    float chips=joint*sat(.79+.73*(aggregate.x-.5));
    base*=1.-.094*edgeWear-.18*hole-.11*lime.scar;
    base=mix(base,base*vec3(.572,.499,.411),halo);
    base=mix(base,vec3(.029,.019,.012)*(.454+.792*dust.a),centre*.78);
    base=mix(base,vec3(.021,.017,.014),rubber*.842);
    base*=1.-.516*chips;
    base+=vec3(.055,.041,.028)*edgeWear*(1.-centre);
    rough=mix(.596,.203,fresh)+.134*(dust.x-.5)+.123*(grit.w-.5)-.139*abrasion-.121*halo;
    rough=clamp(rough+.224*hole+.126*chips,.129,.863);
    clearLayer=(.164+.649*fresh)*(1.-.54*hole)*(1.-chips);
    vec3 surface=.171*lime.slope+.163*sand.slope;
    float height=-.00043*hole-.0007*lime.scar-.00014*grit.x-.0026*chips+.00008*rubber;
    vec2 d=vec2(dot(dFdx(localPoint),surface),dot(dFdy(localPoint),surface))-vec2(dFdx(height),dFdy(height));
    normal=normalize(normal+slopeFrame(normal,d)*(1.-.74*fresh));
    occlusion=1.-.211*hole-.44*chips;
    patina=.423*(dust.x-.5)+.367*(lime.corrosion-.5)+.247*(grit.x-.5)-.101*shoulder;
    metal=0.;
    micro=vec2(0.);
}

void formedFinish(inout vec3 base, inout vec3 normal, inout float rough,
                  inout float metal, inout vec2 micro, inout float patina,
                  inout float occlusion, inout float clearLayer){
    vec3 dpdx=dFdx(localPoint), dpdy=dFdy(localPoint);
    float px=max(max(length(dpdx),length(dpdy)),1.e-6);
    vec3 w=abs(cross(dpdx,dpdy));
    w/=max(max(w.x,max(w.y,w.z)),1.e-18);
    w=w*w; w/=max(dot(w,vec3(1)),1.e-12);
    float f=uv.y;
    vec3 x=localPoint+vec3(f,f*.615+.317,f*.218+.655);
    // One flow field runs down all sides. The two shorter length scales
    // are triplanar. This avoids stretching the pits across a return.
    vec2 side=vec2(x.x+.761*x.z,x.y);
    vec2 st=side+vec2(.047*x.y,.43*x.z-.19*x.x);
    vec4 tide=texture(randomMap,st*.316+.629);
    vec4 grime=texture(randomMap,st*1.651+.437);
    vec4 fall=texture(randomMap,vec2(side.x+.008*tide.x-.006*grime.x,side.y)*vec2(2.731,.071));
    Stock oxide=stockAt(x*3.11,w);
    Stock grain=stockAt(x*16.43+.377,w);
    float field=oxide.corrosion-.5;
    float grit=grain.corrosion-.5;
    float marks=oxide.scar;
    float pits=grain.scar;
    float cavity=1.-smoothstep(.059,.77,gi.a);
    // Avoid spreading a fillet's wear onto a long adjoining flat triangle.
    float localBend=max(length(dFdx(n))/max(1.e-6,length(dpdx)),
                        length(dFdy(n))/max(1.e-6,length(dpdy)));
    float bend=uv.x*mix(.18,1.,smoothstep(3.,26.,localBend));
    float lip=smoothstep(.087,.635,bend);
    float trough=smoothstep(.024,.493,-bend);
    float shelter=sat(.67*cavity+.68*trough);
    float streak=edgeBand(.77*fall.r+.23*tide.a+.12*field,.602,.842,0.);
    float pool=sat((.26+.78*normal.y)*(.24+.63*shelter+.34*grime.r));
    float stain=.452*oxide.corrosion+.236*grain.corrosion+.201*grime.a+.111*tide.x;
    float aa=min(.083,px*9.);
    float smudge=sat(.25+.52*field+.26*(tide.x-.5)+.28*streak+.7*shelter);
    float soil=smudge*smudge;
    float line=smoothstep(.12,.58,marks);
    float height=0.;
    float bump=.065, tooth=.045;
    patina=.081*(tide.x-.5)+.088*field+.054*grit;
    metal=.0;
    micro=vec2(0.);
    occlusion=1.-.18*shelter;
    if(kind==LACQUER||kind==PORCELAIN||kind==TINPLATE||kind==PRESSED){
        bool coach=kind==LACQUER, cell=kind==PORCELAIN;
        bool can=kind==TINPLATE;
        bool panel=kind==PRESSED;
        float sill=coach?1.-smoothstep(.341,.723,localPoint.y+.235*(tide.a-.5)):0.;
        // In protected recesses the top film stains. At outward bends it
        // wears through to the undercoat, then to the steel substrate.
        float edge=lip*smoothstep(.42,.82,.63*oxide.corrosion+.37*tide.x);
        float fatigue=stain+.079*shelter+.123*marks+.029*streak+.104*lip+.068*sill+.031*pits;
        if(coach)fatigue+=.031*streak+.042*marks+.029*sill+.024*lip;
        if(cell)fatigue+=.023*marks+.027*lip+.027*trough;
        float onset=coach?.821:cell?.809:can?.863:.78;
        float primer=edgeBand(fatigue,onset-.056,onset-.001,aa);
        float lost=edgeBand(fatigue,onset-.009,onset+.036,aa);
        float grimeMask=sat(.71*soil+.28*streak+.59*sill*grime.a+.23*pool);
        float powder=smoothstep(.2,.82,tide.x+.116*field);
        vec3 deposit=mix(vec3(.032,.022,.015),vec3(.149,.111,.063),powder);
        float rub=sat(.19*marks+.61*edge+.12*lip);
        vec3 rust=mix(vec3(.037,.013,.008),vec3(.247,.071,.016),sat(grime.x+grit));
        vec3 chip=mix(rust,vec3(.329,.308,.275),rub);
        base*=1.-.21*grimeMask-.061*streak-.152*shelter;
        base=mix(base,deposit,grimeMask*(coach?.233:panel?.437:.314));
        base=mix(base,mix(vec3(.18,.134,.074),vec3(.264,.241,.179),tide.y),primer*.79);
        base=mix(base,chip,lost);
        base+=vec3(.037,.032,.026)*line*lip;
        metal=lost*(.153+.74*rub);
        float polish=1.-sat(.73*primer+.56*grimeMask+.19*line+.26*pits);
        rough=(coach?.189:cell?.171:can?.284:.39)+.177*grimeMask+.13*grit+.055*field;
        rough=mix(rough,.717-.464*rub,lost);
        clearLayer=(coach?.94:cell?.8:can?.49:.21)*polish;
        // A pressed skin has a broad wave, then orange peel, then chipped
        // edges. Keep each frequency range in the part's own space.
        vec2 warp=texture(randomMap,st*.088+.349).yz-.5;
        float lumber=panel?.041:coach?.018:.013;
        vec3 low=vec3(warp.x,warp.y,-.59*warp.x+.34*warp.y)*lumber;
        vec2 tilt=vec2(dot(dpdx,low),dot(dpdy,low));
        normal=normalize(normal+slopeFrame(normal,tilt));
        patina+=(panel?.315:.057)*(tide.a-.5)-.082*streak;
        bump=(panel?.106:cell?.034:.024)+.132*lost;
        tooth=(panel?.099:.029)+.055*grimeMask+.114*lost;
        height=-.000096*primer-.000087*lost-.000041*line;
        if(coach){
            // Fine orange peel above the sill, stone damage on exposed
            // returns, and fan-shaped deposits low down. Wash trails cut
            // through the film of dirt instead of darkening it uniformly.
            vec2 wall=vec2(x.z+.77*x.x-.34*x.y,x.y+.11*x.z);
            vec4 dirt=texture(randomMap,wall*.623+.53);
            vec4 fade=texture(randomMap,st*.102+.143);
            float coarse=sprayResidue(wall,.0317,px,grime.y);
            float fine=sprayResidue(wall+.041,.00943,px,grain.corrosion);
            float fan=1.-smoothstep(.335,.88,localPoint.y+.29*(dirt.x-.5)+.19*(fade.x-.5));
            float rainShadow=1.-.82*streak;
            float flecks=sat(1.34*coarse+.91*fine)*(.16+.84*fan);
            float film=smoothstep(.39,.811,.42*dirt.w+.27*grime.x+.31*oxide.corrosion);
            float mud=sat(.56*film*fan*rainShadow+.84*flecks+.16*lip*film);
            vec3 clay=mix(vec3(.032,.016,.009),vec3(.193,.126,.069),dirt.x+.245*grit);
            base=mix(base,clay,mud*.89);
            patina+=.225*(fade.r-.5)+.22*field+.104*grit+.18*(dirt.x-.5)-.188*film;
            rough+=.168*mud+.034*(dirt.r-.5);
            clearLayer*=1.-.87*mud;
            height+=.00029*flecks-.000074*film;
            bump+=.021+.102*mud;
            tooth+=.021+.152*mud;
        }
        occlusion*=1.-.171*primer*(1.-lost);
    }else if(kind==BRIGHTWORK){
        float salts=edgeBand(stain+.108*trough+.038*streak+.065*marks,.675,.837,aa);
        float breakthrough=edgeBand(stain+.146*trough+.073*marks,.781,.862,aa);
        float tarnish=sat(.21*pool+.63*soil+.42*salts);
        float stria=texture(randomMap,(side+.016)*vec2(.641,64.7)).x-.5;
        float clean=smoothstep(.44,.8,.54*grime.x+.18*tide.a+.38*lip);
        vec3 under=mix(vec3(.046,.018,.009),vec3(.266,.121,.046),grime.x);
        base*=1.-.274*tarnish-.068*line;
        base=mix(base,under,breakthrough);
        metal=mix(.936,.167,breakthrough);
        rough=.136+.07*field+.272*tarnish+.081*marks+.099*stria-.061*clean+.235*breakthrough;
        patina+=.104*stria;
        bump=.016+.058*salts;
        tooth=.021+.062*salts;
        height=-.000037*marks-.000081*breakthrough;
    }else if(kind==VULCANIZED){
        // Compressed rubber polishes on the ridges of the mould. Soot
        // collects below them. Keep even the darkest letters legible.
        float dust=sat(.295*pool+.472*soil+.166*trough+.204*streak);
        float bloom=smoothstep(.537,.917,.64*grime.x+.36*oxide.corrosion+.087*field);
        base*=.98+.23*field+.082*grit-.27*trough;
        base+=vec3(.049,.041,.032)*dust+vec3(.009,.009,.008)*bloom;
        rough=.48+.126*field+.136*soil-.13*lip+.086*grit;
        patina+=.21*(tide.a-.5);
        bump=.093;tooth=.131;
        height=-.000052*marks-.00005*pits;
    }else if(kind==CARDSTOCK){
        float fold=smoothstep(.17,.92,lip+.382*line);
        float scuff=smoothstep(.66,.893,stain+.23*fold+.093*line);
        base=mix(base,vec3(.52,.401,.222),scuff*.72);
        base*=1.-.29*soil-.086*shelter;
        patina+=.14*(grime.a-.5)+.108*grit;
        rough=.641+.177*grit+.114*scuff;
        bump=.043;tooth=.132;
        height=-.000056*line;
    }else if(kind==HARDWOOD){
        // The long local X axis is the saw direction for work surfaces.
        vec2 cut=vec2(x.x,x.z+.61*x.y);
        vec4 vein=texture(randomMap,cut*vec2(.175,6.8)+tide.yz*.018);
        float pore=texture(randomMap,cut*vec2(.59,24.67)+.04*vein.zw).x;
        float sanded=smoothstep(.167,.79,lip*.79+.21*streak+.83*line);
        float lines=smoothstep(.49,.825,.52*vein.x+.21*vein.a+.27*pore);
        base=mix(base,vec3(.279,.162,.083),sanded*.61);
        base*=1.-.29*soil-.22*lines;
        vec2 saw=vec2(cut.x*.053,(cut.y+.007*(tide.x-.5))*1.317);
        vec4 banding=texture(randomMap,saw+.18);
        float rays=sin(1913.*cut.y+14.02*banding.r+2.6*vein.r);
        float split=(1.-smoothstep(.0012,.0041+px,abs(fract(cut.y/.105)-.5)*.105))*min(1.,.0028/px);
        float visible=1.-smoothstep(.0015,.0042,px);
        patina+=.591*(vein.x-.5)+.37*(pore-.5)-.18*streak+.45*(banding.r-.5);
        patina+=.085*rays*visible-.175*split;
        rough=.44+.21*soil+.15*vein.a+.114*lines-.17*sanded;
        height=-.000239*lines-.00028*marks-.000114*pore;
        bump=.116;tooth=.107;
    }
    vec3 slope=bump*oxide.slope+tooth*grain.slope;
    vec2 tilt=vec2(dot(dpdx,slope),dot(dpdy,slope))-vec2(dFdx(height),dFdy(height));
    normal=normalize(normal+slopeFrame(normal,tilt));
    patina=clamp(patina,-.62,.65);
    rough=clamp(rough,.105,.94);
}

// Broad, pigmented return through a narrow dielectric coat. The wet top
// reflection is evaluated with the ordinary GGX lobe. The base consumes
// a small fraction of diffuse energy and traverses the coating twice.
vec3 baseLobe(vec3 N,vec3 V,vec3 L,vec3 diffuse,float strength,float rough){
    float nl=max(dot(N,L),0.);
    float nv=max(dot(N,V),.0004);
    vec3 H=normalize(V+L);
    float nh=sat(dot(N,H));
    float hv=sat(dot(H,V));
    float a2=sq(sq(clamp(.291+rough*.5,.34,.62)));
    float D=a2/sq(nh*nh*(a2-1.)+1.);
    float G=.5/max(.00001,nl*sqrt(nv*nv*(1.-a2)+a2)+nv*sqrt(nl*nl*(1.-a2)+a2));
    float transmission=.96*(1.-pow5(1.-hv));
    return diffuse*(strength*D*G*nl*sq(transmission));
}
