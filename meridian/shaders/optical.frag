#version 430
// A single path per camera sample, through real, oriented mesh interfaces.
// Diffuse and straight shadow rays have their own treatment of these faces.
#define OPTICAL_PATH
#define INSERTS
#include "rays.glsl"
#include "instances.glsl"
#include "hit_normal.glsl"
#include "planet.glsl"
#include "panels.glsl"
#include "reflections.glsl"
uniform mat4 viewProjection;
uniform vec3 eye;
uniform vec2 glassZ, stratum;
uniform sampler2D underColor, underDepth;
uniform int reflectMode;
in vec3 p, normalWorld, tint;
in vec2 properties;
flat in int kind;
out vec4 outColor;

// Reflected images of real area lights are important on curved glass. The
// lighting quads need not have an emissive mesh in the world BVH.
vec3 cardImage(vec3 x,vec3 d,float distanceLimit,float rough){
    vec3 result=vec3(0.);
    for(int i=0;i<cardCount;i++){
        Card c=cards[i];
        vec3 n=normalize(cross(c.u.xyz,c.v.xyz));
        float angle=dot(n,d);
        if(angle<=.00001)continue;
        float t=dot(c.anchor.xyz-x,n)/angle;
        if(t<=0.||t>=distanceLimit)continue;
        vec3 q=x+d*t-c.anchor.xyz;
        vec2 size=vec2(length(c.u.xyz),length(c.v.xyz));
        vec2 at=abs(vec2(dot(c.u.xyz,q),dot(c.v.xyz,q)))/size;
        vec2 gap=at-.5*size;
        float blur=.0001+(.00037+rough*rough*.19)*t;
        float w=1.-smoothstep(-blur,blur,max(gap.x,gap.y));
        if(w<=0.)continue;
        int inst;
        if(intersectAll(x,d,true,t,inst)<0)
            result+=w*c.emission.rgb*specularScale(c)*beamProfile(c,d);
    }
    return result;
}

vec3 mirrorLight(vec3 x,vec3 d,float rough){
    vec3 source=reflectMode!=0 ? pathRadiance(x,d,rough,.18) : reflectedSky(d,rough);
    float w=.00467+rough*rough*.6;
    float disc=1.-smoothstep(w*.72,w*1.35,length(d-sun));
    if(disc>.0)source+=sunlight*visible(x,d)*disc*min(1100.,.024/(w*w));
    return source+cardImage(x,d,740.,rough);
}

// Re-use the exact lit HDR value only if the corresponding BVH hit is
// visible on the film. Hidden, off-screen and back-facing hits still have
// their own world-space radiance, not a clamped copy of the screen border.
vec3 sourceLight(vec3 x, vec3 d, float dist, float rough, bool miss){
    vec3 light=cardImage(x,d,dist,rough);
    vec4 projected=viewProjection*vec4(x+d*dist,1.);
    vec2 uv=projected.xy/projected.w*.5+.5;
    if(projected.w>0. && all(greaterThan(uv,vec2(0.))) && all(lessThan(uv,vec2(1.)))){
        float depth=textureLod(underDepth,uv,0.).x;
        float z=glassZ.y/(depth*2.-1.+glassZ.x);
        if((miss&&depth>=.999999) || (!miss&&abs(z-projected.w)<max(.0025,.008*projected.w)))
            return light+textureLod(underColor,uv,0.).rgb;
    }
    return light+pathRadiance(x,d,rough,.4);
}

float fresnel(float eta,float a,float b){
    float s=(eta*a-b)/max(.000001,eta*a+b);
    float p=(a-eta*b)/max(.000001,a+eta*b);
    return clamp((s*s+p*p)*.5,0.,1.);
}

void main(){
    // The nearest rasterised interface is in contact with air. Interior
    // faces only participate via the BVH once the ray enters the volume.
    if(kind==224 || dot(normalWorld,eye-p)<=0.)discard;
    seed=hash(uint(gl_FragCoord.x)*59077u+uint(gl_FragCoord.y)*71993u);
    vec3 d=normalize(p-eye), x=p, n=normalize(normalWorld);
    vec3 shade=vec3(0.), throughput=vec3(1.);
    vec3 glass=vec3(1.), liquid=vec3(1.);
    int slot=kind, medium=0; // 0 air, 1 glass, 2 liquid
    bool tagged=properties.x>=1.1&&properties.x<=2.&&properties.y>=0.&&properties.y<=.5;
    float index=tagged?properties.x:1.52;
    float rough=tagged?properties.y:.018;
    vec3 trans=pow(clamp(tint,vec3(.0001),vec3(1.)),vec3(2.2));
    vec3 front=vec3(0.);
    for(int bounce=0;bounce<12;bounce++){
        if(dot(n,d)>0.)n=-n;
        if(slot==223)glass=trans;
        else liquid=trans;
        int nextMedium=(slot==224?3:(slot==223?1:2))-medium;
        if(nextMedium<0 || nextMedium>2)break;
        float before=medium==1?index:(medium==2?1.333:1.);
        float after=nextMedium==1?index:(nextMedium==2?1.333:1.);
        float eta=before/after;
        vec2 xi=fract(stratum+vec2(rand(),rand()));
        float slope=rough*rough;
        vec3 micro=cosineDir(n,min(.21,slope*slope*xi.x/max(.03,1.-xi.x)),TAU*xi.y);
        if(dot(micro,d)>-.0001)micro=n;
        float ci=clamp(dot(micro,-d),0.,1.);
        float k=1.-eta*eta*(1.-ci*ci);
        vec3 returned=reflect(d,micro);
        if(k>0.){
            float ct=sqrt(k);
            float f=fresnel(eta,ci,ct);
            if(medium==0){
                front=mirrorLight(x+n*.00016,returned,rough);
                shade+=throughput*f*front;
            }else{
                // First-order estimate for the dim internal return. A path
                // with total internal reflection below is traced explicitly.
                shade+=throughput*f*front*.62;
            }
            throughput*=1.-f;
            d=normalize(eta*d+(eta*ci-ct)*micro);
            medium=nextMedium;
        }else d=returned;
        if(max(max(throughput.r,throughput.g),throughput.b)<.00015)break;

        int inst;
        float t=740.;
        traceInterfaces=true;
        int hit=intersectRange(x,d,false,t,inst,-1,.000014);
        traceInterfaces=false;
        int loc=hit>=0?maskedTriangles[hit]:-1;
        float packedValue=loc<-1?-maskCorners[-2-loc].w:0.;
        if(medium==1)throughput*=pow(glass,vec3(t*100.));
        if(medium==2)throughput*=pow(liquid,vec3(t*20.));
        if(packedValue<1.){
            shade+=throughput*sourceLight(x,d,t,rough,hit<0);
            throughput=vec3(0.);
            break;
        }
        x+=d*t;
        n=hitDirection(hit,inst,x);
        int code=int(packedValue);
        slot=222+(code>>18);
        index=1.+float((code>>8)&1023)*.001;
        rough=float(code&255)*.002;
        trans=coating(faces[hit]);
    }
    outColor=vec4(clamp(shade+throughput*front*.28,vec3(0.),vec3(55000.)),1.);
}
