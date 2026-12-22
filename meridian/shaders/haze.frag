#version 430
#include "rays.glsl"
#include "instances.glsl"
#include "panels.glsl"
uniform bool localLights;
uniform vec3 airFlow,mistProfile;
uniform float fieldTime;
float fogSeed(vec3 v){
    vec3 a=fract(v*vec3(.1077,.1137,.0983));
    a+=dot(a,a.yzx+31.617);
    return fract((a.x+a.y)*a.z);
}
float fogLayer(vec3 q){
    vec3 k=floor(q),a=fract(q);
    a=a*a*(3.-2.*a);
    vec3 x=vec3(1.,0.,0.),y=x.zxy,z=x.yzx;
    return mix(mix(mix(fogSeed(k),fogSeed(k+x),a.x),
                   mix(fogSeed(k+y),fogSeed(k+x+y),a.x),a.y),
               mix(mix(fogSeed(k+z),fogSeed(k+x+z),a.x),
                   mix(fogSeed(k+y+z),fogSeed(k+x+y+z),a.x),a.y),a.z);
}
float banks(vec3 q){
    q.xz-=airFlow.xy*(fieldTime*.23);
    float level=max(0.,q.y-mistProfile.y)/max(.21,mistProfile.z);
    q*=vec3(.149,.74,.227);
    float billow=fogLayer(q);
    float wisps=fogLayer(q*2.7+.92*billow+vec3(0.,fieldTime*.14,.0));
    return exp(-level)*smoothstep(.28,.77,billow*.71+wisps*.37);
}
// A closed homogeneous volume in world space. Uniform samples in optical
// depth invert the truncated Beer distribution between entry and first hit.
uniform vec3 eye,axisX,axisY,axisZ,sun,sunlight,ambient,fill;
uniform vec3 lowAir,highAir,albedo;
uniform vec2 pixel,zDecode,solarSample;
uniform float extinction,anisotropy,stratum;
uniform sampler2D cameraDepth;
in vec2 st;
out vec4 outColor;
vec2 volume(vec3 o,vec3 d){
    vec3 inv=1./(d+vec3(1.e-12));
    vec3 a=(lowAir-o)*inv,b=(highAir-o)*inv;
    vec3 back=max(a,b),front=min(a,b);
    return vec2(max(max(front.x,front.y),front.z),min(min(back.x,back.y),back.z));
}
// Sample the distance along the camera ray according to a regularized
// inverse-square falloff around the luminaire. A point close to a small
// headlight is extremely unlikely under uniform sampling of a long ray.
vec3 localScatter(vec3 ray,float start,float end,float xi) {
    vec3 incoming=vec3(0.);
    for(int i=0;i<cardCount;i++){
        Card c=cards[i];
        vec3 delta=c.anchor.xyz-eye;
        float z=dot(delta,ray);
        vec3 perp=delta-z*ray;
        float h=sqrt(dot(perp,perp)+c.anchor.w);
        vec2 angles=atan((vec2(start,end)-z)/h);
        float span=angles.y-angles.x;
        float omega=span*c.anchor.w/h;
        vec3 amount=extinction*c.emission.rgb*omega;
        if(max(amount.x,max(amount.y,amount.z))<.00008)continue;
        float s=z+h*tan(angles.x+span*fract(xi+float(i)*.618034));
        vec3 q=eye+ray*s;
        vec3 d=c.anchor.xyz-q;
        float len=max(.00001,length(d));
        vec3 l=d/len;
        float spot=max(0.,dot(l,normalize(cross(c.u.xyz,c.v.xyz))));
        float g=anisotropy;
        float phase=.25*(1.-g*g)/pow(max(.0001,1.+g*g-2.*g*dot(ray,l)),1.5);
        vec3 flux=amount*(phase*spot*beamProfile(c,l));
        if(dot(flux,vec3(1.))<.00003)continue;
        int blocker;
        float t=len-.001;
        if(intersectAll(q,l,true,t,blocker)<0){
            float attenuation=exp(-extinction*(s-start+min(len,max(.0,volume(q,l).y))));
            incoming+=flux*attenuation;
        }
    }
    return incoming;
}
void main(){
    vec2 uv=2.*st-1.+pixel;
    vec3 ray=normalize(axisZ+uv.x*axisX+uv.y*axisY);
    float depth=texelFetch(cameraDepth,ivec2(gl_FragCoord.xy),0).r;
    float z=depth>=1.?1600.:zDecode.y/(2.*depth-1.+zDecode.x);
    vec2 d=volume(eye,ray);
    float start=max(d.x,0.),end=min(d.y,z/dot(ray,axisZ));
    if(end<=start)discard;
    float sigma=extinction;
    if(mistProfile.x>0.){
        float amount=0.;
        for(int i=0;i<8;i++){
            float s=mix(start,end,(float(i)+.5)/8.);
            amount+=banks(eye+ray*s);
        }
        sigma*=mix(1.,.51+amount*.378,mistProfile.x);
    }
    float opacity=1.-exp(-sigma*(end-start));
    float g=anisotropy;
    float phase=.25*(1.-g*g)/pow(max(.0001,1.+g*g-2.*g*dot(ray,sun)),1.5);
    vec3 u=normalize(cross(sun,abs(sun.z)>.96?vec3(1.,0.,0.):vec3(0.,0.,1.)));
    vec3 L=normalize(sun+solarSample.x*u+solarSample.y*cross(sun,u));
    seed=hash(uint(gl_FragCoord.x)*59077u+uint(gl_FragCoord.y)*71993u);
    float trans=0.;
    float xi=fract(stratum+rand());
    for(int k=0;k<2;k++){
        float t=start-log(max(.0000001,1.-.5*(float(k)+xi)*opacity))/sigma;
        vec3 samplePoint=eye+t*ray;
        float back=max(0.,volume(samplePoint,L).y);
        trans+=.5*exp(-extinction*back)*visible(samplePoint,L);
    }
    vec3 scattered=opacity*(sunlight*phase*trans+ambient+fill*.15);
    if(localLights)scattered+=localScatter(ray,start,end,xi);
    outColor=vec4(albedo*scattered,opacity);
}
