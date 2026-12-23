#ifdef RAIN
#include "rainfield.glsl"
uniform float wetness, wetClock, fallRatio;
uniform int wheelCount;
uniform vec4 wheelPath[64],wheelRidge[64];

// A tyre sweeps water from the middle and pushes it into a raised lip.
// Evaluate the swept capsule in metres. Only coplanar pavement is touched.
vec3 squeeze(float px,float grain){
    float track=0.;
    vec2 wave=vec2(0.);
    for(int i=0;i<wheelCount;i++){
        vec4 shape=wheelRidge[i];
        if(abs(p.y-shape.x)>.032)continue;
        vec2 axis=wheelPath[i].zw-wheelPath[i].xy;
        vec2 offset=p.xz-wheelPath[i].xy;
        float u=sat(dot(offset,axis)/dot(axis,axis));
        float force=mix(shape.z,shape.w,u);
        vec2 separation=offset-axis*u;
        float dist=length(separation);
        float hw=shape.y*(1.01+.12*(grain-.5));
        if(dist>hw*2.)continue;
        float d=dist/hw,blur=min(.35,px/hw);
        vec2 outward=separation/max(.0001,dist);
        float edge=d-1.28+.3*force;
        float lip=.249*edge*exp(-19.*edge*edge);
        wave+=force*lip*outward*(1.-blur);
        track=max(track,force*(1.-smoothstep(.68-blur,.97+blur,d)));
    }
    return vec3(wave,track);
}

// Local, expanding capillary rings. The phase and centre are independent of
// the camera. Each impulse starts and ends at zero slope. Filter across a
// projected pixel so distant water doesn't sizzle during a tracking shot.
vec2 rings(vec2 x, float px){
    vec2 g=x*5.7, result=vec2(0.);
    float clock=wetClock*(1.72+.012*rainfall);
    if(px>.027 || fallRatio<=0.)return result;
    for(int y=-1;y<=1;y++)for(int k=-1;k<=1;k++){
        vec2 key=floor(g)+vec2(k,y);
        float elapsed=clock+hash2(key+12.7);
        float age=fract(elapsed);
        vec2 offset=key+floor(elapsed)*vec2(.31,5.035);
        vec2 r=g-key-vec2(hash2(offset),hash2(offset+51.32));
        float distance=length(r);
        float phase=distance-age*.97;
        float amplitude=(smoothstep(.0,.11,age)-smoothstep(.18,.98,age));
        float ring=sin(phase*46.)*exp(-86.*phase*phase);
        result+=amplitude*ring*r/max(.012,distance);
    }
    return result*(.021+.00026*rainfall)*(1.-smoothstep(.003,.026,px))*fallRatio;
}

// Differentiate a spherical cap in its own local frame. dFdx(height)
// would give an entire 2x2 quad the same tiny droplet highlight.
vec3 bodyBeads(vec2 q,float pitch,float px){
    vec2 grid=q/pitch;
    vec2 key=floor(grid);
    vec2 r=vec2(hash2(key+73.1),hash2(key+11.7));
    vec2 delta=fract(grid)-(.18+r*.64);
    float rad=.035+.116*hash2(key*.832);
    const vec2 aspect=vec2(1.,.85);
    vec2 pond=delta*aspect;
    float dist=length(pond);
    float footprint=max(.0001,px*.52/pitch);
    float cover=1.-smoothstep(rad-footprint,rad+footprint,dist);
    cover*=min(1.,rad*rad/(footprint*footprint));
    float cap=smoothstep(.17,.8,r.y)*cover;
    float depth=sqrt(max(.18*rad*rad,rad*rad-dist*dist));
    return vec3(cap*pond*aspect/depth,cap);
}

void coatRain(inout vec3 base, vec3 geoNormal, inout vec3 normal, inout float rough,
              inout float metal, inout float water, float px){
    vec3 inside=.5*volumeSize-abs(p-volumeCenter);
    float bounds=smoothstep(.0,.21,min(inside.x,min(inside.y,inside.z)));
    float openSky=1.-smoothstep(.003,.028,roofHeight(p)-p.y);
    float rain=wetness*openSky*bounds;
    if(bounds<=0.||wetness<=0.)return;
    if(kind==CURRENT||kind==LAKE){
        vec2 perturbation=rings(p.xz,px);
        normal=normalize(normal+vec3(perturbation.x,0.,perturbation.y)*rain);
    }else if(kind>=CEDAR || kind==30 || kind==29){
        // The rain visibility map excludes sheltered boards and dry paper
        // inside the house. Retain the material texture under the wet layer.
        vec4 stain=texture(randomMap,localPoint.xz*.467+localPoint.y*.094);
        float cover=sat(rain*(.59+.69*stain.z)*(.39+.61*max(0.,geoNormal.y)));
        float sheen=kind==MOSS?.42:kind==LOAM?.64:kind==REED?.31:
                    (kind==IGUSA||kind==HERI)?.14:(kind==SHIKKUI||kind==EARTH)?.21:(kind==HEMP||kind==SPUN)?.26:1.;
        base*=1.-.319*cover;
        water=max(water,.78*cover*sheen);
        rough=mix(rough,.106+.134*stain.w,cover*sheen);
        if(cover>.04 && geoNormal.y>.19){
            vec2 flecks=rings(p.xz,px)*cover*sheen;
            normal=normalize(normal+vec3(flecks.x,0.,flecks.y));
        }
    }else if(kind==LACQUER){
        // Beads remain registered to moving panels, including during a stop
        // under a roof. Small beads break the reflections between larger runs.
        vec2 wetWall=vec2(localPoint.z+.82*localPoint.x,localPoint.y+.051*localPoint.x);
        vec2 panel=abs(geoNormal.y)<.71?wetWall:localPoint.xz;
        panel+=uv.y*vec2(.919,.269);
        vec4 dew=texture(randomMap,panel*.71+.659);
        vec4 front=texture(randomMap,panel*.123+.497);
        vec2 drift=vec2(.007*(front.x-.5)+.0017*(dew.r-.5),0.);
        vec4 stream=texture(randomMap,(panel+drift)*vec2(3.915,.172)+.077);
        vec2 dx=dFdx(panel),dy=dFdy(panel);
        float pitch=max(length(dx),length(dy));
        float flow=smoothstep(.654,.881,stream.x+.188*(dew.w-.5)+.141*(front.a-.5));
        vec3 beads=bodyBeads(panel,.0137,pitch)+bodyBeads(panel-.027,.0231,pitch);
        beads+=.83*bodyBeads(panel+.237,.037,pitch)*smoothstep(.31,.72,front.a);
        beads+=.61*bodyBeads(panel+vec2(.016,.017),.0056,pitch);
        beads*=smoothstep(.083,.65,dew.w+.326*dew.x)*(1.-.83*flow);
        float glaze=wetness*sat(.204+.352*stream.z+.61*flow+.687*beads.z+.163*front.r);
        vec2 slope=.629*vec2(dot(dx,beads.xy),dot(dy,beads.xy))-.000085*vec2(dFdx(flow),dFdy(flow));
        normal=normalize(normal+slopeFrame(normal,slope)*wetness);
        rough=mix(rough,.105+.036*dew.x,glaze*(1.-metal*.65));
        base*=1.-.139*glaze-.073*flow;
        return;
    }
    if(kind==VULCANIZED){
        vec4 film=texture(randomMap,vec2(localPoint.x+localPoint.y*.78,localPoint.z)*1.193+uv.y);
        float damp=wetness*smoothstep(.094,.773,film.x+.172*film.z);
        base*=1.-.28*damp;
        rough=mix(rough,.231+.096*film.w,.78*damp);
        return;
    }
    if(kind==CARPAINT){
        vec2 side=vec2(localPoint.z+.83*localPoint.x,localPoint.y+.38*localPoint.x);
        vec2 panel=abs(geoNormal.y)<.64?side:localPoint.xz;
        vec4 streak=texture(randomMap,panel*vec2(1.37,.057)+.711);
        vec4 frost=texture(randomMap,panel*.297+.29);
        float trail=smoothstep(.576,.758,streak.x)*smoothstep(.23,.84,frost.w);
        vec2 dx=dFdx(panel),dy=dFdy(panel);
        float span=max(length(dx),length(dy));
        vec3 beads=bodyBeads(panel,.0146,span)+bodyBeads(panel+.02,.0347,span);
        float film=(.34+.23*streak.z+.37*trail)*wetness;
        float covered=sat(beads.z);
        rough=mix(rough,.124+.03*frost.z,sat(film+covered));
        base*=1.-.122*film-.103*trail;
        vec2 slope=.47*vec2(dot(dx,beads.xy),dot(dy,beads.xy))-.00015*vec2(dFdx(trail),dFdy(trail));
        normal=normalize(normal+slopeFrame(normal,slope)*wetness);
        return;
    }
    if(kind==PUDDLE){
        vec2 current=texture(randomMap,p.xz*.281+wetClock*vec2(-.017,.003)).yz-.5;
        vec2 waves=rain*(rings(p.xz,px)+current*.041);
        vec4 rake=texture(randomMap,p.xz*vec2(.082,.219)+.27);
        vec4 grit=texture(randomMap,p.xz*1.161+.147);
        float shallow=smoothstep(.51,.89,rake.w+.14*grit.y);
        waves+=(rake.yz-.5)*.021+shallow*.064*(grit.xy-.5);
        base*=.97+.54*shallow;
        water=1.-shallow*.31;
        vec3 track=squeeze(px,grit.x)*wetness;
        waves+=track.xy;
        normal=normalize(normal+vec3(waves.x,0.,waves.y));
        rough=.084+rain*.035+.095*shallow+.083*track.z;
        return;
    }
    bool road=kind==ASPHALT;
    bool hard=road||kind==CONCRETE||kind==PAVER||kind==PLINTH||kind==QUAY||kind==SCREED;
    if(hard && geoNormal.y>.86){
        // Saturated high points break the image into fine glints. Water fills
        // low points first. Even a sheltered stretch of tarmac stays damp.
        vec4 basin=texture(randomMap,p.xz*.023+vec2(.33,.151));
        vec4 middle=texture(randomMap,p.xz*.121+.57);
        vec4 grit=texture(randomMap,p.xz*1.383+.38);
        float level=.52*basin.x+.21*basin.w+.19*middle.x+.08*grit.w;
        float wet=road?bounds*wetness:rain;
        float threshold=.73-.235*wet;
        float pool=smoothstep(threshold-.042,threshold+.046,level+.026*(grit.x-.5));
        float depth=wet*pool;
        float film=wet*(.66+.23*middle.w);
        vec3 track=squeeze(px,grit.x)*wetness;
        depth*=1.-.86*track.z;
        film*=1.-.33*track.z;
        vec2 chop=(middle.yz-.5)*.043+(grit.yz-.5)*.031;
        vec2 ripples=rings(p.xz,px)*rain+track.xy;
        vec3 flatN=normalize(geoNormal+vec3(chop.x+ripples.x,0.,chop.y+ripples.y));
        normal=normalize(mix(normal,flatN,max(depth*.995,film*.77)));
        base*=1.-.49*wet-.163*depth;
        rough=mix(rough,.239+.184*grit.x+.064*(middle.w-.5),wet);
        rough=mix(rough,.081+.088*middle.w,depth);
        rough=mix(rough,.391+.094*grit.y,track.z);
        base*=1.-.115*track.z;
        metal*=1.-wet;
        water=max(water,max(depth,film));
    }else if(rain>0. && geoNormal.y>.15 && (kind==ENAMEL||kind==LIVERY||kind==STEELWORK||kind==ZINC||kind==GUM||kind==PRESSED||kind==BRIGHTWORK||kind==PORCELAIN)){
        // Top-facing hard surfaces carry a thinner, discontinuous layer.
        vec4 drops=texture(randomMap,localPoint.xz*4.6);
        float beads=smoothstep(.46,.79,drops.w)*rain*smoothstep(.15,.83,geoNormal.y);
        rough=mix(rough,.123+.11*drops.x,beads);
        normal=normalize(normal+vec3(drops.y-.5,0.,drops.z-.5)*beads*.19);
        water=max(water,beads*.72);
    }
}
#endif
