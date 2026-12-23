#version 430
#include "rays.glsl"
#include "instances.glsl"
#include "panels.glsl"
uniform bool localLights;
uniform vec3 airFlow;
uniform float fieldTime;
#include "air.glsl"
// A closed homogeneous volume in world space. Uniform samples in optical
// depth invert the truncated Beer distribution between entry and first hit.
uniform vec3 eye,axisX,axisY,axisZ,sun,sunlight,ambient,fill;
uniform vec3 albedo;
uniform vec2 pixel,zDecode,solarSample;
uniform float stratum;
uniform sampler2D cameraDepth;
in vec2 st;
out vec4 outColor;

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
    float sigma=airSigma(eye,ray,start,end);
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
