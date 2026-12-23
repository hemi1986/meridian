// Landscape materials. Cross-stream uv.x is in metres. The downstream
// coordinate is cumulative transit time, integrated along the actual bed.
const int CEDAR=193, SLATE=194, LOAM=195, MOSS=196, REED=197, WASHI=198;
const int TILE_ROOF=199, CURRENT=200, CANOPY=201, STONEWARE=202, LIME=203;
const int LAKE=204, DISTANT=205, PIGMENT=206, HEMP=207, SPUN=208;
const int IGUSA=209, HERI=210, SHIKKUI=211, EARTH=212;
const int LINING=213;

// Interpolate the colour of the same bundle along the swept surface.
// Neighbours receive unrelated fibres. The longitudinal breakup rate and
// circular fibre count are independent. At a seam both sides map to lane 0.
vec2 yarnBands(float turns,float count,float along){
    float cell=turns*count;
    float lane=mod(floor(cell),count);
    float segment=floor(along);
    float small=1.-smoothstep(.31,.91,fwidth(cell));
    float l=smoothstep(.04,.96,fract(along));
    float grain=mix(hash2(vec2(lane,segment)),hash2(vec2(lane,segment+1.)),l);
    float edge=2.*fract(cell)-1.;
    float body=smoothstep(.04,.61,1.-abs(edge));
    return small*vec2((grain-.5)*body+.43*(body-.675),edge*(1.-edge*edge));
}

void landscapeFinish(inout vec3 a,vec3 G,inout float rough,inout float metal,
                     inout vec2 bump,inout float patina,inout float cavity,inout float water){
    metal=0.;
    vec2 p2=vec2(dot(localPoint,vec3(.54,.42,-.713)),dot(localPoint,vec3(.408,.61,.741)));
    // Preserve planar texture scale on the front of a timber frame. The
    // old oblique projection foreshortens one axis on a vertical wall.
    if(kind==SHIKKUI||kind==EARTH)p2=mat2(.91,.414,-.414,.91)*localPoint.xy+vec2(.197,.391)*localPoint.z;
    if(kind==LINING)p2=mat2(.922,.388,-.388,.922)*uv;
    vec4 patchwork=texture(randomMap,.1137*p2+.02);
    vec4 m=texture(randomMap,.643*p2+patchwork.zw*.1);
    vec4 pores=texture(randomMap,p2*6.72);
    float px=max(length(dFdx(p)),length(dFdy(p)));
    if(kind==LAKE){
        water=1.;
        bump=vec2(0.);
        patina=0.;
        rough=.037;
        a*=.27;
    }else if(kind==PIGMENT){
        // Pigmented timber. Age rings follow height above the still water
        // locally, so the band stays on the posts during camera motion.
        vec2 key=vec2(localPoint.x+localPoint.z*.893,localPoint.y);
        vec4 scuff=texture(randomMap,key*vec2(4.72,.24)+.024*pores.zw);
        vec4 flakes=texture(randomMap,key*vec2(1.82,.79)+m.xy*.087);
        float crack=smoothstep(.765,.915,flakes.a*.51+scuff.g*.47+pores.x*.19);
        float stain=1.-smoothstep(.04,.319,localPoint.y+.051*(m.x-.5)+.063*pores.w);
        float mark=1.-smoothstep(.018,.074,localPoint.y+.016*(pores.a-.5));
        a=mix(a,vec3(.143,.056,.029),crack);
        a*=mix(vec3(1.),vec3(.27,.44,.54),stain);
        a=mix(a,vec3(.014,.019,.012),mark*.79);
        patina=.127*(scuff.r-.5)+.174*(pores.w-.5)+.46*(m.g-.5);
        bump=vec2(scuff.ra-.5)*.021+.019*(pores.zy-.5)+.039*crack*(flakes.ag-.5);
        rough=.236+.183*m.y+.21*crack-.115*stain;
    }else if(kind==DISTANT){
        vec2 face=vec2(dot(localPoint,vec3(-.801,.331,.505)),dot(localPoint,vec3(.127,.92,-.263)));
        vec4 crowns=texture(randomMap,.047*face+.018*patchwork.zy);
        vec4 spray=texture(randomMap,.368*face+.093*crowns.xz);
        float gaps=smoothstep(.22,.74,.38*patchwork.r+.47*spray.g+.31*m.b);
        vec3 deciduous=vec3(1.37,1.14,.91);
        a*=mix(vec3(.77,.85,1.),deciduous,smoothstep(.38,.72,crowns.b+.11*spray.g));
        patina=(gaps-.5)*.81+.77*(m.z-.5)+.57*(spray.a-.5);
        cavity*=mix(.48,.96,gaps);
        bump=.29*(m.gb-.5)+.37*(patchwork.ag-.5);
        if(uv.x< -1.5){
            // Clustered needles and leaves. World-space lobes break up long
            // planar highlights at the horizon, even with no wind.
            vec4 fleck=texture(randomMap,.021*face+.0042*m.zx);
            float light=smoothstep(.22,.79,.69*fleck.z+.49*crowns.a);
            float shade=clamp(.596+.321*uv.y+.194*(light-.5),.34,1.);
            a*=vec3(.94,.88,.84)*shade;
            patina+=.47*(fleck.z-.5);
            cavity*=mix(.68,.92,light);
            bump+=.32*(fleck.yw-.5);
        }
        rough=.956;
    }else if(kind==CURRENT){
        vec2 st=vec2(uv.x,uv.y-fieldTime);
        // A broad travelling wave and finer advection with distinct phase.
        vec4 swell=texture(randomMap,st*vec2(.233,.362));
        vec4 wave=texture(randomMap,st*vec2(.634,.927)+.139*swell.xy);
        vec4 crest=texture(randomMap,st*vec2(1.71,2.1)+wave.zw*.274);
        float obstacle=smoothstep(.319,.818,tint.y);
        float breakup=smoothstep(.32,.68,.39*swell.x+.43*wave.w+.24*crest.z);
        float web=1.-smoothstep(.025,.109+px,abs(wave.x+crest.z*.184-.549));
        float foam=clamp(obstacle*(.21+.88*smoothstep(.26,.61,breakup+.09*crest.y))
                       + .59*web*sqrt(obstacle)*smoothstep(.41,.66,crest.w),0.,1.);
        float run=sin(st.y*19.31+st.x*5.7+swell.y*4.6);
        float fine=1.-smoothstep(.006,.068,px);
        bump=(swell.yz-.5)*.179+(wave.yz-.5)*.133+vec2(.022*run,.068*run)*fine;
        bump+=fine*(crest.yz-.5)*(.062+.174*foam);
        rough=mix(.086+.044*wave.z,.338,foam);
        water=1.-.85*foam;
        // The deep tint and foam mask are authored independently of the sky.
        a=mix(min(a,vec3(.031,.083,.073))*(.68+.46*swell.w),vec3(.57,.609,.55),foam);
        patina=.19*(wave.x-.5);
    }else if(kind==STONEWARE){
        // Iron freckles, throwing lines and runs in an uneven fired glaze.
        // Object-space heights are shared across the chip and the turned body.
        vec2 pot=vec2(localPoint.x+localPoint.z*.632,localPoint.y);
        vec4 iron=texture(randomMap,pot*vec2(4.712,1.27)+.013*m.xy);
        vec4 speck=texture(randomMap,p2*22.2);
        float grains=smoothstep(.676,.83,.66*speck.a+.49*speck.r);
        float runs=smoothstep(.4,.678,.62*iron.z+.31*pores.y+.15*iron.y);
        float grooves=sin(localPoint.y*1263.+3.91*iron.x+2.6*pores.w)*exp(-px*381.);
        float lip=smoothstep(.101,.104,localPoint.y+.00073*(iron.z-.5));
        a=mix(a,a*vec3(.43,.29,.232),.61*runs);
        a+=vec3(.067,.041,.018)*smoothstep(.42,.9,iron.x);
        a=mix(a,vec3(.064,.031,.019),grains*.84);
        a*=1.-.33*lip;
        rough=.189+.149*iron.z+.23*grains;
        patina+=.21*(iron.y-.5)+.063*grooves+.226*(pores.a-.5);
        bump+=vec2(.041*(iron.w-.5),.016*grooves)+.027*(speck.xy-.5);
    }else if(kind==IGUSA || kind==HERI){
        // u runs the length of one mat. The stems pass across it while
        // the threads binding them together run the other way.
        vec4 warpStain=texture(randomMap,uv*vec2(.31,1.37)+.023);
        vec4 faded=texture(randomMap,uv*vec2(2.46,.133)+warpStain.yx*.067);
        float moisture=smoothstep(.57,.823,.47*m.x+.47*patchwork.y+.197*pores.z);
        vec2 st=uv+vec2(.00049,.00086)*(warpStain.xy-.5);
        if(kind==IGUSA){
            vec2 phase=st/vec2(.00227,.0146);
            vec2 bound=1.-smoothstep(vec2(.19),vec2(.57),fwidth(phase));
            vec2 wave=6.283185*phase;
            float pair=sin(.5*wave.x)*sin(.5*wave.y)*bound.x*bound.y;
            float core=cos(wave.x)*bound.x;
            float valley=cos(wave.y)*bound.y;
            float lash=smoothstep(.69,.999,valley);
            vec4 grass=texture(randomMap,uv*vec2(15.97,.071)+.016*warpStain.zw);
            float bleach=.52*warpStain.z+.33*grass.z+.26*faded.z;
            float stroke=dot(grass.rg-.5,vec2(.24,.21));
            a*=mix(vec3(.85,.89,.764),vec3(1.091,1.02,.99),bleach);
            a*=mix(vec3(1.),vec3(.497,.534,.319),moisture*.61);
            patina=.19*(m.g-.5)+.28*(faded.w-.5)+stroke+.096*core-.113*lash-.071*pair;
            bump=vec2(.207*sin(wave.x),.079*sin(wave.y))*bound+.079*(grass.wy-.5);
            cavity*=1.-.138*lash-.058*max(-core,0.);
            rough=.619+.141*warpStain.y+.113*moisture;
        }else{
            // Worn indigo binding. Filter both the small chevrons and
            // the two crossed families of cotton threads in screen space.
            vec2 thread=vec2(st.x+st.y,st.x-st.y)*vec2(1210.,1150.);
            vec2 rib=vec2(st.x+.7*st.y,st.x-.7*st.y)*88.;
            vec2 warp=sin(thread*6.283185)*(1.-smoothstep(vec2(.18),vec2(.52),fwidth(thread)));
            vec2 twill=cos(rib*6.283185)*(1.-smoothstep(vec2(.19),vec2(.61),fwidth(rib)));
            float fadedCotton=smoothstep(.485,.834,.53*m.r+.33*warpStain.b+.17*faded.a);
            a=mix(a*vec3(.68,.969,1.215),vec3(.164,.138,.093),fadedCotton*.411);
            patina=.14*twill.x*twill.y+.061*(warp.x+warp.y)+.33*(pores.a-.5)-.31*moisture;
            rough=.817+.08*warpStain.w;
            bump=.11*warp+.047*twill+.071*(pores.zw-.5);
        }
    }else if(kind==SHIKKUI || kind==EARTH){
        vec4 bleed=texture(randomMap,uv*vec2(.431,.092)+.055*m.rg);
        vec4 flow=texture(randomMap,uv*vec2(2.86,.295)+.033*bleed.xy);
        vec4 sand=texture(randomMap,uv*vec2(10.98,9.78)+.002*pores.xy);
        float drip=smoothstep(.47,.871,.25*m.z+.396*bleed.z+.34*flow.r+.108*pores.g);
        float clump=smoothstep(.553,.813,.525*m.w+.414*pores.r+.184*sand.z);
        if(kind==SHIKKUI){
            // The broad contact stains come from the bay, per vertex. A
            // finer, vertically stretched layer breaks up their boundary.
            a*=mix(vec3(1.),vec3(.562,.491,.41),drip*.572);
            a=mix(a,vec3(.084,.073,.051),clump*.263);
            patina=.22*(pores.r-.5)+.19*(m.z-.5)+.303*(sand.a-.5)-.157*clump;
            rough=.739+.135*flow.w+.083*clump;
            bump=.117*(pores.xw-.5)+.22*(sand.gb-.5)+.069*(m.ag-.5);
            cavity*=1.-.282*clump;
        }else{
            vec4 straw=texture(randomMap,uv*vec2(.816,15.46)+.039*flow.ga);
            float chip=smoothstep(.683,.86,.625*straw.r+.462*sand.w);
            a=mix(a,vec3(.533,.374,.193),.647*chip);
            patina=.437*(pores.z-.5)+.51*(sand.x-.5)-.232*drip-.21*clump;
            rough=.842+.143*bleed.w;
            bump=.26*(pores.rb-.5)+.34*(sand.zw-.5)+.19*(straw.yw-.5);
            cavity*=1.-.317*clump;
        }
    }else if(kind==LIME){
        vec2 wall=vec2(localPoint.x+.791*localPoint.z,localPoint.y);
        vec4 waterline=texture(randomMap,wall*vec2(.51,.21)+.165*m.zx);
        vec4 bloom=texture(randomMap,wall*vec2(2.84,.491)+.137*waterline.xy);
        float salt=smoothstep(.403,.761,waterline.g*.51+bloom.x*.43+.12*pores.w);
        float damp=smoothstep(.3,.72,waterline.y*.64+.38*bloom.z-.125*localPoint.y+.16);
        float edge=smoothstep(.48,.97,.611*m.w+.47*bloom.w+.21*pores.a);
        a=mix(a,a*vec3(.46,.395,.326),damp*.759+salt*.23);
        a=mix(a,vec3(.141,.112,.067),edge*edge*.49);
        patina+=.23*(pores.w-.5)+.31*(m.w-.5);
        rough=.762+.196*bloom.y;
        bump+=.17*(pores.rg-.5)+.14*(m.xy-.5);
        cavity*=1.-.25*edge;
    }else if(kind==CEDAR || kind==LINING){
        // Fibres follow each board's long axis, even across a sloping eave.
        vec4 warp=texture(randomMap,uv*vec2(.36,.163)+.12);
        vec2 timber=uv+vec2(.011*(warp.z-.5)+.018*(m.x-.5),0.);
        float heart=0.,ring=0.;
        if(kind==LINING){
            // Distort the grain around occasional branch sockets. Fall off
            // inside each tile so that the cut faces have no tiled edges.
            vec2 spacing=vec2(.121,.341);
            vec2 key=floor(uv/spacing);
            vec2 center=vec2(.5)+vec2(.218,.422)*(vec2(hash2(key+7.),hash2(key+59.))-.5);
            vec2 dp=(fract(uv/spacing)-center)*spacing;
            float radius=.007+.012*hash2(key+13.);
            float scale=step(.73,hash2(key));
            float r=length(dp*vec2(1.,.592))/radius;
            float cell=scale*(1.-smoothstep(1.05,2.38,r));
            timber.x+=.016*cell*dp.x*inversesqrt(dp.x*dp.x+.000017);
            float line=r*3.1+.169*m.b;
            float read=1.-smoothstep(.261,.714,fwidth(line));
            heart=cell*(1.-smoothstep(.43,1.3,r));
            ring=cos(6.283185*line)*cell*read;
        }
        vec4 bands=texture(randomMap,timber*vec2(3.21,.059)+.713);
        vec4 fibres=texture(randomMap,timber*vec2(14.03,.39)+.03);
        float grain=smoothstep(.45,.751,.52*bands.r+.54*fibres.y);
        float checks=smoothstep(.578,.83,.31*m.r+.53*bands.x+.29*fibres.z);
        float grey=smoothstep(.371,.74,.58*patchwork.z+.44*m.y);
        a=mix(a,vec3(dot(a,vec3(.33,.56,.11)))*vec3(.84,.923,.89),grey*.71);
        patina+=.39*(fibres.w-.5)+.47*(warp.y-.5)-.28*grain-.517*checks;
        bump=vec2(.141*(bands.y-.5)+.143*(fibres.z-.5),.05*(pores.a-.5));
        cavity*=1.-.51*checks;
        rough=.49+.24*bands.w;
        if(kind==LINING){
            a*=vec3(1.,.976,.921)*(1.-.514*heart+.123*ring);
            rough=clamp(rough+.153*heart,.39,.87);
            bump+=.034*ring;
            cavity*=1.-.23*heart;
        }
    }else if(kind==HEMP){
        // u wraps one ply. v measures arclength along its helical centreline.
        // Integer turns and local dirt carry across the seam. Fade both
        // scales of yarn before they alias on the receding line.
        float lay=5.*uv.x-uv.y/.028;
        float fibre=4.*lay+2.*uv.x-.196*pores.x+.038*m.x;
        float coarse=1.-smoothstep(.15,.64,fwidth(lay));
        float fine=1.-smoothstep(.12,.59,fwidth(fibre));
        float groove=cos(6.283185*lay);
        float thread=cos(6.283185*fibre);
        float grime=smoothstep(.57,.777,.39*patchwork.w+.55*m.x+.214*pores.y);
        vec2 st=vec2(uv.y*.64,sin(6.283185*uv.x)*.019);
        vec4 lint=texture(randomMap,st+.045*patchwork.yz);
        a*=mix(vec3(1.),vec3(.515,.574,.423),grime);
        patina=.43*(lint.x-.5)+.37*(pores.a-.5)+.24*(m.y-.5)
              -.227*coarse*groove+.17*fine*thread;
        bump=vec2(1.,-.293)*(.131*coarse*sin(6.283185*lay)-.094*fine*sin(6.283185*fibre))
            +.146*(pores.xy-.5);
        cavity*=1.-.24*coarse*smoothstep(.37,.99,groove);
        rough=.571+.209*lint.w+.078*grime;
    }else if(kind==SPUN){
        // u winds once per strand. v is arclength in metres. Only integer
        // harmonics can cross the seam without changing colour or slope.
        // Direction changes are in turns, not absolute offsets of each hair.
        float lay=uv.x-uv.y/.140;
        vec4 roving=texture(randomMap,vec2(lay+.17,uv.y*.327));
        float turn=lay+.019*(roving.x-.5)+.011*(m.x-.5)+.0041*sin(uv.y*139.+roving.w);
        vec4 brush=texture(randomMap,vec2(turn-.151,uv.y*.148+.121));
        vec4 lint=texture(randomMap,vec2(2.*turn+.007*brush.a,uv.y*1.17+.291));
        float bundle=13.*turn+.236*brush.x+.073*roving.z;
        float fibre=83.*turn+.388*brush.a+.127*lint.g;
        float stray=217.*turn+1.69*roving.a+.453*lint.r;
        // A 12 mm ply has lanes about 0.65, 0.35 and 0.21 mm apart.
        vec2 yarn=yarnBands(lay+.0071*m.y+.0056*roving.x,57.,uv.y*174.2)
                +.86*yarnBands(lay+.0038*roving.z+.0024*m.x,107.,uv.y*261.+13.7)
                +.79*yarnBands(lay+.0017*brush.x+.0018*pores.y,181.,uv.y*517.3);
        float mid=1.-smoothstep(.19,.62,fwidth(bundle));
        float fine=1.-smoothstep(.17,.61,fwidth(fibre));
        float silk=1.-smoothstep(.19,.61,fwidth(stray));
        float grime=smoothstep(.57,.777,.39*patchwork.w+.55*m.x+.214*pores.y);
        vec3 angles=6.283185*vec3(bundle,fibre,stray);
        vec3 ridge=cos(angles);
        vec3 filament=sin(angles);
        float crack=mid*smoothstep(.26,.997,ridge.x);
        float groove=fine*smoothstep(.12,.997,ridge.y);
        // Fade unavailable structure into the base tone as the footprint grows.
        float light=.39*(brush.x-.5)+.82*(lint.w-.5)+.28*(roving.z-.5)+.993*yarn.x
            +.64*(lint.y-.5)+.32*(pores.a-.5)+.197*(m.y-.5);
        a*=mix(vec3(1.25,1.005,.84),vec3(.559,.536,.372),grime);
        patina=clamp(light-.35*crack-.37*groove+.233*silk*ridge.z
                     +.103*mid+.118*fine,-.87,1.35);
        bump=vec2(1.,-.268)*(.127*mid*filament.x+.167*fine*filament.y+.111*silk*filament.z
             +.337*yarn.y+.47*(lint.z-.5)+.19*(brush.y-.5))+.209*(pores.xy-.5);
        cavity*=1.-.24*crack-.13*groove;
        rough=.571+.209*lint.w+.078*grime;
    }else if(kind==REED || kind==WASHI){
        float width=kind==REED?.0044:.00088;
        float fibres=sin(uv.x*6.28318/width+pores.r)*exp(-px/width);
        float warp=sin(uv.y*6.28318/.023)*exp(-px/.023);
        patina+=.041*warp+.089*fibres+.089*(pores.g-.5);
        if(kind==REED){
            vec4 dirt=texture(randomMap,localPoint.xz*.462+.041*m.rg);
            float wetEdge=smoothstep(.608,.728,.53*patchwork.a+.426*dirt.y+.17*pores.w);
            patina+=.244*(dirt.z-.5)-.295*wetEdge;
            a*=mix(vec3(1.),vec3(.67,.684,.39),wetEdge);
        }else{
            float spots=smoothstep(.66,.823,.392*m.w+.512*patchwork.x+.243*pores.y);
            a*=mix(vec3(1.),vec3(.672,.437,.39),spots);
        }
        bump+=vec2(.105*fibres,.073*warp);
        rough=kind==REED?.67:.88;
    }else if(kind==TILE_ROOF){
        float lichen=smoothstep(.617,.766,.512*patchwork.y+.423*m.y+.193*pores.z);
        a=mix(a,vec3(.119,.122,.059),lichen*.69);
        bump+=.11*(m.gb-.5)+.121*(pores.yz-.5);
        patina+=.44*(patchwork.b-.5)+.21*(m.r-.5);
        rough=.304+.24*patchwork.x+lichen*.17;
    }else if(kind==CANOPY){
        float delta=abs(uv.x-.5);
        float spine=(1.-smoothstep(.009,.029+fwidth(delta),delta))*(1.-smoothstep(.05,.21,fwidth(delta)));
        float veins=sin((uv.y-.493*delta)*(45.+12.*uv.y))*(1.-smoothstep(.023,.132,fwidth(uv.y)));
        a*=vec3(.959,1.17,.828);
        patina+=.26*spine+.062*veins+.131*(m.y-.5);
        bump=vec2(.13*spine*sign(uv.x-.5),.023*veins);
        rough=.36+.202*m.a;
    }else{
        // Fine fracture lines and clumps break up a much longer bedding scale.
        vec4 fault=texture(randomMap,p2*1.76+.193*m.rg);
        float crack=(1.-smoothstep(.002,.056,abs(fault.x-.52)))*smoothstep(.36,.61,m.x);
        float mineral=smoothstep(.548,.82,.39*m.z+.39*patchwork.y+.31*pores.w);
        float scatter=.68*(fault.y-.5)+.49*(pores.w-.5)+.43*(m.x-.5);
        bump+=.23*(pores.yz-.5)+.216*(fault.yz-.5)+.15*(m.xy-.5);
        patina+=scatter-.572*crack;
        cavity*=1.-.448*crack;
        // Use the surface normal for the second texture projection. This
        // breaks the long streaks that one planar mapping leaves on rocks.
        vec2 face=vec2(dot(localPoint,vec3(-.801,.331,.505)),
                       dot(localPoint,vec3(.127,.92,-.263)));
        vec4 grit=texture(randomMap,face*3.23+patchwork.zx*.014);
        vec4 lichen=texture(randomMap,face*.387+grit.ra*.092);
        float felt=smoothstep(.405,.679,dot(vec3(m.w,lichen.w,pores.w),vec3(.29,.57,.287)));
        float leaflets=smoothstep(.387,.644,grit.x*.57+.323*pores.x+.12*lichen.r);
        float damp=smoothstep(.344,.663,.75*lichen.r+.29*patchwork.x);
        if(kind==MOSS){
            a*=vec3(.92+.188*pores.w,1.13,.77);
            a=mix(a*vec3(.39,.49,.59),a*(1.17+.38*leaflets),.62*felt+.38*leaflets);
            a*=1.-.41*damp;
            patina+=.475*(pores.x-.5)+.46*(grit.w-.5);
            rough=.857+.1*felt;
            bump=bump*1.42+.368*(grit.gb-.5);
        }else if(kind==SLATE){
            float bed=localPoint.y+.1*localPoint.x+.11*localPoint.z;
            float speck=sin(bed*168.+1.64*fault.x+3.9*lichen.a)*exp(-px*76.);
            a+=vec3(.046,.029,.018)*mineral;
            a=mix(a,vec3(.097,.108,.036),felt*smoothstep(-.4,.74,G.y)*.71);
            a*=1.-.38*damp;
            patina+=.14*speck+.47*(grit.w-.5)+.41*(lichen.w-.5);
            rough=.59+.137*m.r-.18*damp;
            bump+=.24*(grit.yz-.5);
        }else{
            float pebble=smoothstep(.49,.74,fault.z*.73+.36*pores.w);
            patina+=.177*pebble+.617*(grit.x-.5);
            a*=mix(vec3(1.),vec3(.51,.705,.367),felt*.91);
            a+=vec3(.036,.024,.016)*smoothstep(.64,.794,grit.w);
            a*=1.-.34*damp;
            rough=.79+.11*patchwork.w;
            bump=bump*1.21+.34*(grit.xy-.5);
        }
    }
}
