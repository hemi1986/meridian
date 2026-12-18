#version 430
#include "rays.glsl"
#include "instances.glsl"
#include "panels.glsl"

uniform sampler2D pixels;
uniform mat4 model;
uniform int selfIndex;
uniform float edgeLight, relight, shadow;
uniform vec3 sun, sunlight, ambient, eye;
uniform vec2 solarSample, stratum;
uniform uint sampleSeed;
in vec3 p,n;
in vec2 uv;
out vec4 outColor;

// Lighting is present in the source already. Exclude its own single-sided relief
// when testing for cast shadows from the set or from another performer.
float reach(vec3 origin,vec3 dir,float limit) {
    vec3 inv=1./(dir+vec3(1e-12));
    for(int i=0;i<modelCount;i++){
        if(i==selfIndex)continue;
        vec4 a=models[i].lower;
        vec4 b=models[i].upper;
        if(!inBox(origin,inv,a.xyz,b.xyz,limit))continue;
        mat4 m=models[i].inv;
        if(traceMesh(int(a.w),int(b.w),(m*vec4(origin,1.)).xyz,mat3(m)*dir,true,limit)>=0)return 0.;
    }
    return 1.;
}
void main(){
    vec4 value=texture(pixels,uv);
    if(value.a<.0005)discard;
    vec3 N=normalize(n);
    vec3 V=normalize(eye-p);
    if(dot(V,model[2].xyz)<=0.)discard;
    vec3 shade=vec3(1.);
    vec3 edge=vec3(0.);
    if(relight>0.||shadow>0.||edgeLight>0.){
        vec3 u=normalize(cross(sun,abs(sun.z)>.96?vec3(1.,0.,0.):vec3(0.,0.,1.)));
        vec3 L=normalize(sun+solarSample.x*u+solarSample.y*cross(sun,u));
        vec3 P=p+.00055*N;
        vec3 incoming=max(vec3(.0),ambient)+sunlight*max(.0,dot(N,L));
        float vis=reach(P,L,1024.);
        vec3 live=ambient+vis*sunlight*max(.0,dot(N,L));
        vec3 rimLight=vis*sunlight*max(0.,dot(L,-V));
        seed=hash(uint(gl_FragCoord.x)*107881u+uint(gl_FragCoord.y)*189781u+sampleSeed);
        for(int i=0;i<cardCount;++i){
            vec3 D;float dist;
            vec3 lamp=cardSample(P,i,fract(stratum+vec2(rand(),rand())),D,dist);
            if(dot(lamp,lamp)==0.)continue;
            float v=reach(P,D,dist);
            vec3 light=lamp*max(0.,dot(N,D));
            incoming+=light;
            live+=v*light;
            rimLight+=v*lamp*max(0.,dot(D,-V));
        }
        shade=mix(vec3(1.),(.056+live)/(.056+incoming),shadow);
        shade*=mix(vec3(1.),clamp(incoming,vec3(.061),vec3(6.)),relight);
        float grazing=pow(1.-clamp(dot(N,V),0.,1.),2.);
        float fringe=1.-textureLod(pixels,uv,3.).a;
        edge=edgeLight*rimLight*(.48*grazing+.74*fringe);
    }
    // Premultiplied scene-linear RGBA, before lens accumulation, bloom and grading.
    outColor=vec4(value.rgb*shade+edge*value.a,value.a);
}
