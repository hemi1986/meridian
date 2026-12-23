// Metric finishes for insert shots. Coordinates are local to the prop,
// even after static batching, instancing or a rigid transformation.
const int JOINERY=214, GLAZE=215, BISCUIT=216, DRINK=217;
const int LEAVES_EDGE=218, BOOKCLOTH=219;
const int FIBRE_PAPER=220, PENCIL_PAINT=221, SHAVED_WOOD=222;

// A mark narrower than the footprint fades to its fractional coverage.
float fineLine(float dist, float radius, float footprint){
    float px=max(footprint,.000002);
    return (1.-smoothstep(max(0.,radius-.5*px),radius+.5*px,abs(dist)))*min(1.,2.*radius/px);
}

// Map world direction vectors to the untransformed prop, including
// instances. Form the basis before any fragment-specific early return.
mat3 vesselSpace(vec3 dx,vec3 dy,vec3 sx,vec3 sy){
    vec3 a=normalize(dx),c=normalize(cross(dx,dy));
    vec3 b=normalize(sx),d=normalize(cross(sx,sy));
    return mat3(b,cross(d,b),d)*transpose(mat3(a,cross(c,a),c));
}

// A camera ray travels through the actual inner contour. The direct sun
// path returns through a locally planar free surface. The baked hemisphere
// remains a diffuse approximation for the bottom and submerged walls.
vec3 insideVessel(vec3 V,vec3 N,vec3 Ng,vec3 L,mat3 orientation,inout vec3 diffuse,out vec3 submerged){
    vec3 up=vec3(0.,1.,0.)*orientation;
    submerged=vec3(0.);
    if(uv.y>2.5||dot(Ng,V)<=0.)return vec3(0.);
    vec3 ray=refract(-V,N,1./1.333);
    if(dot(ray,up)>=-.005)return vec3(0.);
    // Start on the refracted line so even an oblique ray keeps the correct lateral position.
    const float advance=.00012;
    vec3 origin=p+advance*ray;
    float t=.82;
    int inst;
    int j=intersectAll(origin,ray,false,t,inst);
    if(j<0||inst!=selfIndex)return vec3(0.);
    Primitive hit=faces[j];
    vec3 albedo=coating(hit);
    if(albedo.r<0.)return vec3(0.);
    vec3 nn=hitDirection(j,inst,origin+t*ray);
    if(dot(nn,ray)>0.)nn=-nn;
    vec3 bottom=origin+t*ray;
    // Art-directed attenuation in inverse metres, separate from tint.
    vec3 sigma=uv.y<.5?vec3(2.4,1.9,1.55):uv.y<1.5?vec3(278.,436.,674.):vec3(14.,42.,88.);
    vec3 tr=exp(-sigma*(t+advance));
    vec3 passView=vec3(1.)-fresnel(vec3(.0204),sat(dot(N,V)));
    vec3 bed=albedo*tr*passView;
    diffuse*=vec3(1.)-tr;
    submerged=bed*(.34+.48*sat(dot(nn,up)));
    float entry=sat(dot(up,L));
    if(entry<.001||max(max(bed.r,bed.g),bed.b)<.00001)return vec3(0.);
    vec3 beam=-refract(-L,up,1./1.333);
    float travel=dot(p-bottom,up)/max(.001,dot(up,beam));
    float nd=sat(dot(nn,beam));
    if(travel<=0.||nd<=0.)return vec3(0.);
    // The projected entry must be inside the circular opening. Reaching
    // the same height outside the vessel is not an unoccluded light path.
    vec3 q=bottom+beam*travel;
    vec3 shift=q-p;
    vec3 translated=localPoint+orientation*shift;
    if(length(translated.xz)>uv.x)return vec3(0.);
    float reach=travel-.0019;
    if(reach>.0003&&intersectAll(bottom+nn*.00022,beam,true,reach,inst)>=0)return vec3(0.);
    q+=up*.00185;
    float exposure=visible(q,L)*lightThrough(q,L,1.e8);
    return bed*sunlight*exp(-sigma*travel)*(1.-fresnel(vec3(.0204),entry))*entry*nd*exposure;
}

float incisions(vec2 p,float px,vec2 origin,float slope){
    vec2 s=mat2(1.,slope,-slope,1.)*p+origin;
    vec2 pitch=vec2(.219,.057);
    vec2 k=floor(s/pitch);
    vec2 d=s-(k+.5)*pitch;
    float pick=hash2(k+origin);
    float len=.018+.072*pick;
    float t=d.x/len;
    float along=1.-smoothstep(.57,1.,abs(t));
    float lean=(hash2(k+.47)-.5)*.24;
    float g=d.y-lean*d.x-.022*(hash2(k+.68)-.5)-.00133*t*t;
    float groove=fineLine(g,.000067+.00029*pick,px);
    float pair=fineLine(g+.0019+.00033*t,.0001,px);
    return along*(groove+.51*pair)*(.25+.75*pick);
}

// White haze in worn finish, dark tannin in open grain and an incomplete
// tide line from a wet foot. The film changes the existing wood lobe.
// There is no coplanar liquid mesh or independent oval of dark albedo.
vec4 cupMarks(vec2 p,float px,float seed,float use,float damp,vec4 dirt,vec4 fleck){
    vec2 origin=vec2(hash2(vec2(seed,.17)),hash2(vec2(seed,.8)));
    vec2 x=mat2(.981,.194,-.194,.981)*p+origin;
    vec2 stepM=vec2(.367,.293);
    vec2 id=floor(x/stepM);
    vec2 local=x-stepM*(id+.5);
    float selector=hash2(id+seed);
    float angle=hash2(id+.21+origin)*TAU;
    vec2 dir=vec2(cos(angle),sin(angle));
    vec2 center=vec2(.157,.085)*(vec2(hash2(id+.74),hash2(id+.82))-.5);
    vec2 d=local-center;
    float ringRadius=.027+.029*hash2(id+.61);
    float edge=length(d)-ringRadius+.0031*(dirt.x-.5)+.00104*(fleck.w-.5);
    float deposit=smoothstep(.04,.48,.61*dirt.x+.34*fleck.z+.22*dot(d,dir)/ringRadius);
    float trace=use*smoothstep(.35,.76,selector+.24*use);
    float pale=fineLine(edge,.0028+.0016*dirt.w,px)*deposit*trace;
    float dark=fineLine(edge+.00077,.00068,px)*trace*deposit;
    float white=smoothstep(.42,.81,hash2(id+origin+.23)+.114*fleck.w);
    // Offset, noncircular spill. Its shoreline is continuous across the
    // planks; the local grain still influences where it soaks in.
    float extent=.024+.031*hash2(id+origin+.76);
    float along=dot(d,dir),across=dot(d,vec2(-dir.y,dir.x));
    float shoreline=length(vec2(along*.82,across*1.23))-extent;
    shoreline+=.024*(dirt.a-.5)+.0031*(fleck.x-.5)+.009*(dirt.x-.5);
    float halo=fineLine(shoreline,.0022,px);
    float pool=1.-smoothstep(-.0014-px,.0016+px,shoreline);
    float fresh=smoothstep(.0,.118,damp)*smoothstep(.93-.68*damp,1.03-.42*damp,selector+.08);
    return vec4(pale*white,pale*(1.-white)*.46+dark*.82,halo*fresh,pool*fresh);
}

void timberInsert(inout vec3 base,inout float rough,inout float patina,inout float water,
                  inout float height,out vec3 slope,vec3 w,float px){
    // Each constant lane consists of an integer registration and a 0..1
    // setting. Padding covers the floating point error of the interpolator.
    vec2 id=floor(uv*.25);
    vec2 control=clamp(uv-4.*id-1.,0.,1.);
    float top=floor(id.y/3.)/64.;
    id.y=mod(id.y,3.);
    float age=control.x;
    float ply=hash2(id+.243);
    vec3 pos=localPoint;
    vec2 xy=pos.xz;
    float z=pos.z-.278*(id.y-1.);
    vec2 source=vec2(ply,hash2(id+.61));
    vec4 dust=texture(randomMap,xy*.69+.1313);
    vec4 tooth=texture(randomMap,xy*5.918+.2392);
    // An eccentric radial cut through a tapering log. The earlywood
    // loops back on itself on flat grain, and continues through end grain.
    vec2 roughCut=vec2(pos.x,z+.34*pos.y);
    vec4 slow=texture(randomMap,roughCut*vec2(.074,.312)+source);
    float taper=.008*(source.x-.5)*pos.x+.024*(slow.w-.5);
    vec2 knotUV=vec2(pos.x-(source.x-.5)*1.48,z-(source.y-.5)*.22);
    knotUV.y+=.125*knotUV.x;
    float knot=length(knotUV*vec2(.39,1.));
    float swirl=exp(-1060.*knot*knot);
    float bow=.007*(slow.x-.5)+.81*knotUV.y*swirl;
    float radial=length(vec2(z+.24*(ply-.5)+bow,.162+.098*source.y+pos.y-top+taper));
    vec2 fibre=vec2(pos.x+.8*ply,z+bow+.31*pos.y+.13*radial);
    vec4 streak=texture(randomMap,fibre*vec2(.218,3.763)+source);
    vec4 pores=texture(randomMap,fibre*vec2(1.13,15.77)+.25*source);
    float phase=radial*(239.+92.*ply)+2.05*slow.x+.32*streak.w;
    float resolved=1.-smoothstep(.22,.64,fwidth(phase));
    float band=cos(TAU*phase);
    float late=resolved*(smoothstep(.22,1.,band)-.27);
    float grainLine=sin(TAU*phase*.528)*(1.-smoothstep(.28,.92,fwidth(phase)));
    float openPore=smoothstep(.613,.863,.59*pores.x+.41*streak.x+.085*late);
    float burl=(1.-smoothstep(.006,.010+px,knot+.0017*streak.w))*.694;
    float comb=cos(1790.*knot+streak.x*4.)*(1.-smoothstep(.00052,.0016,px));
    float marks=incisions(xy,px,vec2(ply,.046),-.69)+incisions(xy,px,vec2(.716,ply),.264);
    marks*=age*smoothstep(.21,.62,tooth.r*.4+dust.x*.6)*w.y;
    vec4 stain=cupMarks(xy,px,id.x,age,control.y,dust,tooth)*w.y;
    float sealed=1.-smoothstep(.21,.865,age*.48+.48*dust.w+.41*streak.x-.23);
    base=mix(base,vec3(.456,.284,.154),.34*marks);
    base+=vec3(.12,.084,.048)*stain.x;
    base*=1.-.327*stain.y-.219*stain.z;
    base*=mix(vec3(1.),vec3(.64,.57,.49),stain.w);
    patina=.81*(streak.x-.5)+.39*(pores.a-.5)-.32*late+.076*grainLine-.28*openPore;
    patina+=.61*(slow.w-.5)+.42*(dust.r-.5)-burl+.102*swirl*comb;
    rough=.59-.234*sealed+.15*openPore+.143*marks+.095*stain.y+.12*(streak.w-.5);
    // Scoring first breaks through the varnish, then exposes paler
    // fibres. Older soaked cuts are darker and less glossy at the rims.
    float fatigue=smoothstep(.57,.98,age)*w.y;
    float run=incisions(xy,px,vec2(.459,ply),.895)+incisions(xy,px,vec2(.322,.184),-.087);
    float scratch=fatigue*min(1.,marks+run*smoothstep(.11,.68,tooth.a+.3*dust.x));
    float lifted=fatigue*smoothstep(.56,.78,.5*dust.w+.32*slow.r+.31*streak.x+.14*openPore);
    float bruise=fatigue*smoothstep(.47,.67,.67*dust.r+.35*slow.a+.053*tooth.r);
    base=mix(base,vec3(.373,.278,.183),.61*scratch);
    base=mix(base,vec3(.216,.171,.124),.38*lifted);
    base*=1.-bruise*vec3(.35,.34,.29);
    patina+=fatigue*(.36*(dust.a-.5)+.28*(tooth.x-.5))-.31*lifted*openPore;
    rough+=.13*lifted+.082*scratch-.071*bruise;
    water=stain.w;
    rough=mix(rough,.125+.043*tooth.w,water);
    height=(-.000037*late-.000078*openPore+.000036*pores.x-.000051*marks)*(1.-.82*water);
    height+=.00016*water+.000041*stain.z;
    height+=fatigue*(.000051*lifted-.000122*scratch);
    slope=vec3(.0051*(streak.y-.5),0.,.042*(streak.z-.5))*(1.-.85*water);
}


void insertFinish(inout vec3 base,inout vec3 normal,inout float rough,inout float metal,
                  inout vec2 micro,inout float patina,inout float cavity,
                  inout float clearLayer,inout float water){
    vec3 dpdx=dFdx(localPoint),dpdy=dFdy(localPoint);
    float px=max(1.e-6,max(length(dpdx),length(dpdy)));
    vec3 w=abs(cross(dpdx,dpdy));
    w/=max(max(w.x,max(w.y,w.z)),1.e-18);
    w=w*w;w/=max(dot(w,vec3(1)),1.e-12);
    micro=vec2(0.);cavity=1.;patina=0.;metal=0.;
    float height=0.;
    vec3 slope=vec3(0.);
    vec3 x=localPoint;
    if(kind==JOINERY){
        timberInsert(base,rough,patina,water,height,slope,w,px);
    }else if(kind==DRINK){
        // The meniscus and the crowns of the larger bubbles are geometry.
        // Leave the central liquid quiet even when the street outside is wet.
        float rim=max(0.,uv.x-length(x.xz));
        vec4 bloom=texture(randomMap,x.xz*4.77);
        float tide=exp(-320.*rim);
        bool bubble=uv.y>2.5;
        float soluble=smoothstep(.35,.91,bloom.x+.16*bloom.w)*tide;
        rough=bubble?.099:.086+.019*bloom.x+.046*soluble;
        water=1.;
        base*=.91+.26*bloom.a+.73*tide;
        if(!bubble&&uv.y>.5)base+=soluble*vec3(.113,.038,.007);
        slope=vec3(bloom.y-.5,0.,bloom.z-.5)*.0031;
    }else if(kind==GLAZE||kind==BISCUIT){
        float age=sat(uv.y);
        float raw=kind==BISCUIT?1.:sat(uv.x);
        vec2 st=vec2(x.x+.69*x.z,x.y-.23*x.x+.28*x.z);
        vec4 haze=texture(randomMap,st*.92+.173);
        vec4 spec=texture(randomMap,st*4.352+.293);
        Stock dust=stockAt(x*7.11,w);
        float foot=1.-smoothstep(.004,.012,x.y+.0027*(haze.a-.5));
        float soot=foot*smoothstep(.21,.72,haze.x+.39*(spec.x-.5))*age;
        float grain=smoothstep(.733,.924,.69*spec.r+.31*dust.corrosion);
        // Subtle striations follow the turning axis.
        float ring=sin(2240.*x.y+3.55*haze.w+.21*spec.x)*(1.-smoothstep(.00054,.0019,px));
        float blemish=sat(.71*haze.a+.23*spec.r+.21*dust.scar);
        // Fine, interrupted crazing. A contour on continuous 3D noise
        // does not acquire a seam at the back of the handle.
        float contour=abs(.74*haze.x+.26*spec.w-.44);
        float crack=(1.-smoothstep(.004,.013+.57*fwidth(contour),contour));
        crack*=age*smoothstep(.59,.82,haze.a+.12*spec.x)*min(1.,.00024/px);
        float abrasion=sat(.74*raw+.4*soot+.13*grain+.36*crack);
        base*=1.-.56*soot-.39*crack-.38*grain;
        base=mix(base,vec3(.124,.087,.046),.23*raw*blemish);
        patina=.135*(haze.x-.5)+.063*(spec.x-.5)+.018*ring;
        rough=mix(.157+.118*blemish+.027*age,.795+.074*(spec.w-.5),raw);
        rough+=.103*soot+.087*crack;
        clearLayer=(1.-raw)*(.879-.42*abrasion);
        height=.000011*ring-.00004*grain-.000044*crack-.000052*raw;
        slope=dust.slope*(.021+.153*raw)+.008*vec3(haze.yz-.5,.0);
        float years=smoothstep(.55,.975,age);
        // Dark iron spots spread through a much wider glaze bloom. The
        // profile follows a turned vessel without an unwrap seam.
        vec2 pot=vec2(x.z-.373*x.y+.19*x.x,x.y+.24*x.x+.16*x.z);
        vec4 wash=texture(randomMap,pot*.617+.364);
        vec4 mineral=texture(randomMap,pot*6.851+.763);
        Stock clay=stockAt(x*1.891,w);
        float mottle=.44*haze.r+.31*wash.w+.25*clay.corrosion;
        float fired=smoothstep(.472,.694,mottle+.23*(spec.x-.5));
        float sootLine=smoothstep(.61,.819,.49*spec.x+.38*wash.r+.28*mineral.a);
        float iron=smoothstep(.662,.81,.45*mineral.r+.26*spec.r+.2*wash.r+.11*haze.a+.13*fired);
        float loss=smoothstep(.595,.799,.38*clay.scar+.44*wash.a+.32*spec.a+.19*grain);
        float crust=smoothstep(.63,.775,.49*haze.a+.26*clay.corrosion+.32*wash.r+.09*mineral.r);
        float depth=x.y-.19*length(x.xz)+.0017*(wash.r-.5)+.00036*(haze.a-.5);
        float line=abs(fract(depth/.054+.51)-.5)*.054;
        float inlay=fineLine(line-.0022,.00052,px)*(.33+.67*smoothstep(.19,.62,mottle));
        inlay*=years*(1.-.86*loss)*(1.-raw);
        base*=1.-years*(.33*fired+.30*sootLine+.31*iron);
        base=mix(base,vec3(.065,.037,.021),.62*inlay);
        base=mix(base,vec3(.415,.287,.178),years*sat(.28*loss+.34*crust+.11*raw));
        patina+=years*(.63*(wash.x-.5)+.74*(haze.a-.5)+.43*(spec.x-.5)-.43*iron-.25*crack);
        rough+=years*(.22*loss+.087*crust+.064*sootLine-.052*fired);
        clearLayer*=1.-years*sat(.66*loss+.47*crust+.25*iron);
        height+=years*(.00004*crust-.000069*loss-.00008*iron)-.000024*inlay;
        slope+=years*((.118+.099*loss)*dust.slope+.076*clay.slope);
        // Freshly exposed clay inside an existing chip is lighter and
        // porous. Dark deposits outline the transition back to glaze.
        float broken=kind==GLAZE?years*smoothstep(.03,.87,raw):0.;
        float edgeDirt=4.*broken*(1.-raw)*(.56+.44*wash.a);
        float pore=smoothstep(.49,.74,.77*mineral.a+.32*spec.r);
        vec3 biscuit=vec3(.476,.337,.216)*(.71+.47*mineral.r+.26*spec.w);
        base=mix(base,biscuit,.76*broken);
        base*=1.-.44*edgeDirt;
        rough+=.089*broken;
        clearLayer*=1.-.91*broken;
        height-=.00018*broken*(.6+.4*pore)+.000053*edgeDirt;
        slope+=broken*.224*dust.slope;
    }else if(kind==FIBRE_PAPER){
        float age=sat(uv.y);
        float slip=step(.5,uv.x);
        vec2 st=x.xz;
        vec2 card=mix(st,st-vec2(.009,-.048),slip);
        vec2 toEdge=mix(vec2(.114,.158),vec2(.081,.0295),slip)-abs(card);
        float rim=min(toEdge.x,toEdge.y);
        vec4 sheet=texture(randomMap,st*.761+vec2(.237,.317));
        vec4 spot=texture(randomMap,st*3.79+.571);
        vec4 fibre=texture(randomMap,st*vec2(4.29,17.114)+.367);
        Stock pulp=stockAt(x*19.81,w);
        float dirt=.59*sheet.r+.32*spot.a+.17*fibre.x;
        float contact=exp(-196.*max(0.,rim+.0033*(dirt-.5)));
        float fray=fineLine(rim-.00014,.00038,px)*(.33+.67*spot.x);
        float fox=smoothstep(.625,.896,.46*sheet.a+.38*spot.x+.22*pulp.corrosion+.15*contact);
        float rust=length((st-vec2(.066,-.15))*vec2(1.,.51));
        float wire=fineLine(abs(st.x-.066)-.0047,.00048,px);
        float oxide=(1.-step(.25,uv.x))*(1.-smoothstep(.004,.012,rust))*(.32+.69*wire);
        // Water migrates inwards from an edge. Dark solids remain along
        // the drying front, with a much paler band on the affected side.
        float level=length((st-vec2(.111,-.164))*vec2(.88,1.34));
        float edge=level-.061+.014*(sheet.a-.5)+.0041*(spot.x-.5)+.00092*(fibre.r-.5);
        float tide=fineLine(edge,.00064,px)+.48*fineLine(edge+.0045,.00041,px);
        float soaked=1.-smoothstep(-.0038,.001,edge);
        float line=dot(vec2(.799,.602),st)+.017+.0011*(sheet.r-.5);
        float fold=fineLine(line,.00036,px)*smoothstep(.074,.131,st.y);
        float score=fineLine(st.x+.0861,.00085,px);
        float scuffed=sat(age*(fray+.53*fold+.68*score));
        float soil=age*sat(.28*contact+.72*oxide+.52*fox+.38*soaked+.55*tide);
        base*=1.-vec3(.409,.623,.761)*soil;
        base=mix(base,vec3(.679,.502,.297),scuffed*.67);
        patina=.135*(fibre.x-.5)+.213*(spot.a-.5)+.179*(sheet.r-.5);
        patina+=age*(.343*(sheet.a-.5)+.381*(spot.x-.5)-.238*fox-.095*fold);
        rough=.769+.116*(fibre.a-.5)+.095*soil-.129*slip-.18*age*score;
        height=.000022*(fibre.r-.5)+.000038*(spot.a-.5)-.000052*scuffed-.000019*soil;
        slope=pulp.slope*(.049+.051*scuffed);
    }else if(kind==PENCIL_PAINT||kind==SHAVED_WOOD){
        vec2 end=x.xy-vec2(0.,.0036);
        float age=sat(uv.y);
        float radius=length(end);
        vec2 stock=vec2(end.x+.41*end.y,x.z);
        vec4 grain=texture(randomMap,stock*vec2(29.33,.967)+.269);
        vec4 tooth=texture(randomMap,stock*vec2(44.147,6.11)+.373);
        vec4 lap=texture(randomMap,stock*vec2(17.79,1.74)+.154);
        if(kind==SHAVED_WOOD){
            // The plane of the glue seam passes through the graphite.
            float seat=fineLine(end.x,.000082,px);
            float fibre=abs(fract((end.x+.000043*grain.w)*1294.)-.5)*.000773;
            float furrow=fineLine(fibre,.000071,px)*smoothstep(.21,.76,grain.r);
            float graphite=smoothstep(.0798,.08248,x.z+.0011*(lap.a-.5));
            float torn=smoothstep(.63,.91,.68*tooth.r+.39*grain.w);
            base*=1.-.39*graphite-.355*seat-.389*furrow-.17*torn;
            patina=.61*(grain.x-.5)+.379*(tooth.a-.5)+.34*(lap.r-.5);
            rough=.814+.091*grain.r-.21*graphite;
            height=.000041*(tooth.a-.5)-.000047*furrow-.000036*torn;
            slope=vec3(tooth.yz-.5,.0)*.112;
        }else{
            float outside=smoothstep(.00382,.00417,radius);
            float grip=1.-smoothstep(.003,.027,abs(x.z-.045));
            float cut=.0685+(.0041569-uv.x)*3.6-x.z;
            float lip=1.-smoothstep(.0,.00169,cut);
            float dent=smoothstep(.643,.831,.61*lap.r+.31*tooth.a+.30*outside+.2*lip);
            float loss=age*sat(1.46*dent+.51*lip+.12*outside);
            base=mix(base,vec3(.719,.441,.197),loss);
            base*=1.-age*grip*(.061+.293*lap.x)-loss*.176;
            patina=.188*(grain.r-.5)+(.169+.38*loss)*(tooth.a-.5);
            rough=.379+.187*age*grip+.194*lap.x+.316*loss;
            height=-.000071*loss+.000018*(grain.a-.5);
            slope=vec3(tooth.yz-.5,.0)*(.018+.097*loss);
            clearLayer=.43*(1.-loss);
        }
    }else if(kind==LEAVES_EDGE){
        vec2 page=vec2(x.x+.621*x.z,x.y);
        vec4 mote=texture(randomMap,page*vec2(3.13,18.3)+.36);
        float layer=(x.y-uv.x)/max(.00008,uv.y)+.123*mote.w;
        float edge=1.-smoothstep(.019,.204,abs(fract(layer)-.5));
        float resolve=1.-smoothstep(.16,.76,fwidth(layer));
        vec4 foxing=texture(randomMap,page*.699+.47);
        patina=-.238*edge*resolve+.344*(mote.r-.5)+.257*(foxing.x-.5);
        base*=1.-vec3(.105,.229,.366)*smoothstep(.62,.87,foxing.r+.27*(mote.x-.5));
        rough=.764;
        height=-.000018*edge*resolve;
        slope=vec3(.018*mote.y,.081*(mote.z-.5),.016*mote.a);
    }else{
        Stock skin=stockAt(x*8.371,w);
        vec2 st=x.xz+vec2(.33,-.74)*x.y;
        vec4 hide=texture(randomMap,st*5.961+.374);
        vec4 press=texture(randomMap,st*.532+.157);
        float age=sat(uv.y);
        bool leather=uv.x<.5;
        bool cloth=uv.x>=.5&&uv.x<1.5;
        float dirt=smoothstep(.32,.868,press.x+.23*(hide.w-.5));
        float grain=abs(2.*skin.corrosion-1.);
        float old=smoothstep(.65,.94,.52*press.w+.26*hide.x+.31*skin.scar+.184*age);
        float scuffed=age*old;
        float crease=1.-smoothstep(.009,.058+.126*fwidth(hide.r),abs(hide.r-.47));
        float pitch=cloth?1712.:1065.;
        float warp=sin(TAU*st.x*pitch)*sin(TAU*st.y*pitch);
        float weave=cloth?warp*(1.-smoothstep(.00019,.00041,px)):0.;
        base=mix(base,vec3(.34,.17,.071),scuffed*.71);
        patina=.491*(press.x-.5)+.37*(hide.a-.5)-.16*grain+.16*weave-.107*crease;
        rough=(leather?.407:cloth?.762:.673)+.12*dirt+.17*scuffed;
        height=.000041*weave-.000037*crease-.000042*scuffed;
        slope=skin.slope*(leather?.133:.069);
    }
    vec2 change=vec2(dot(dpdx,slope),dot(dpdy,slope))-vec2(dFdx(height),dFdy(height));
    normal=normalize(normal+slopeFrame(normal,change));
    patina=clamp(patina,-.77,.84);
    rough=clamp(rough,.084,.942);
}
