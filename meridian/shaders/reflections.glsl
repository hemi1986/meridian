uniform bool reflectedLights;

#ifdef REFLECT_AIR
#include "air.glsl"
uniform vec3 airTint;
#endif
vec3 throughAir(vec3 X,vec3 D,float reach,vec3 source){
#ifdef REFLECT_AIR
    vec2 span=volume(X,D);
    float start=max(span.x,0.),end=min(span.y,reach);
    if(start>=end)return source;
    float sigma=airSigma(X,D,start,end);
    float opacity=1.-exp(-sigma*(end-start));
    float g=anisotropy;
    float phase=.25*(1.-g*g)/pow(max(.0001,1.+g*g-2.*g*dot(D,sun)),1.5);
    // One deterministic quadrature point in optical depth. Direct sky and
    // sun illuminate the reflected air. Local panels remain a primary pass.
    float s=start-log(max(.0000001,1.-.5*opacity))/sigma;
    vec3 q=X+D*s;
    float through=exp(-extinction*max(0.,volume(q,sun).y))*visible(q,sun);
    vec3 inscatter=airTint*(sunlight*phase*through+ambient+fill*.15);
    return mix(source,inscatter,opacity);
#else
    return source;
#endif
}

// Importance sample one real panel at the mirror hit. Sampling a side of
// the rectangle still works at a grazing angle or a narrow beam boundary.
// Only that selected panel costs a shadow ray. Radiance varies with the
// current pose, occlusion and circuit, including along a reverse camera.
vec3 reflectedLocal(vec3 x,vec3 N){
    vec3 incoming=vec3(0.),toward=vec3(0.);
    float total=0.,chosen=0.,range=0.;
    for(int k=0;k<cardCount;k++){
        vec3 dir; float d;
        vec3 flux=cardSample(x,k,vec2(rand(),rand()),dir,d);
        flux*=max(0.,dot(N,dir));
        float w=dot(flux,Luma);
        total+=w;
        if(w>0. && rand()*total<w){
            toward=dir;
            incoming=flux;
            chosen=w;
            range=d;
        }
    }
    int obj;
    if(chosen<=0.||intersectAll(x,toward,true,range,obj)>=0)return vec3(0.);
    return incoming*(total/chosen);
}

vec3 pathRadiance(vec3 origin,vec3 D,float rough,float backGain){
    float t=740.;int inst;
    int j=intersectAll(origin,D,false,t,inst);
    if(j==-1){
        vec3 radiance=reflectedSky(D,rough);
#ifdef LIGHTNING
        radiance+=discharge(origin,D);
#endif
        return throughAir(origin,D,1600.,radiance);
    }
    Primitive face=faces[j];
#ifdef INSERTS
    vec3 nn=hitDirection(j,inst,origin+D*t);
#else
    vec3 nn=faceNormal(face)*mat3(models[inst].inv);
#endif
    bool back=dot(nn,D)>0.;
    if(back)nn=-nn;
    vec3 base=coating(face);
    if(base.r<0.){
        float gain=1.6;
        if(reflectedLights){
            int kind=surfaceTag(j)>>3;
            // Undo the diffuse bake's deliberately softened emitter.
            if(kind==5)gain=8.7/1.38;
            else if(kind==31)gain=13.91/1.38;
            else if(kind==14)gain=35./1.38;
            else if(imported(kind))gain=1.;
        }
        return throughAir(origin,D,t,abs(base)*lampGain(j)*(back?backGain:1.)*gain);
    }
    float nl=max(.0,dot(nn,sun));
    if(nl>.0)nl*=visible(origin+D*t+nn*.002,sun);
    float sphere=clamp(1.-max(.0,edge*edge),0.,1.);
    float nd=clamp((dot(nn,fillDir)+.25)*.75,0.,1.);
    // Approximate a diffuse return from a bright sky but never add a
    // fixed radiance in an unlit room or on a moonless night.
    vec3 skylight=min(vec3(.056),sunlight*.04+fill*.31);
    vec3 value=sunlight*nl+ambient+fill*sphere*nd+skylight;
    if(reflectedLights&&cardCount>0){
        uint saved=seed;
        value+=reflectedLocal(origin+D*t+nn*.0008,nn);
        seed=saved;
    }
    return throughAir(origin,D,t,base*value);
}
