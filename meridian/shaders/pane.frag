#version 430
#include "rays.glsl"
#include "instances.glsl"
#include "planet.glsl"
#include "reflections.glsl"

uniform vec3 eye;
uniform mat4 model;
uniform float corner, reflectance, roughness, residue;
uniform int reflectMode;
uniform vec2 extent, stratum;
in vec3 p;
in vec2 q;
out vec4 outColor;

void main(){
    vec2 d=abs(q)-extent+corner;
    float edgeDistance=length(max(d,0.))+min(max(d.x,d.y),0.)-corner;
    vec4 veil=texture(randomMap,q*.69);
    vec4 fleck=texture(randomMap,q*1.91);
    if(edgeDistance>0.)discard;
    vec3 N=model[2].xyz;
    vec3 V=normalize(eye-p);
    if(dot(N,V)<0.)N=-N;
    // A film left by cleaning is strongest along the gasket. Avoid painting
    // reflections onto the backdrop. The rays stay attached to this surface.
    float film=residue*(.26+exp(103.*edgeDistance)*.74);
    float haze=film*(.019+.041*veil.x+.12*pow(max(fleck.y,0.),7.));
    N=normalize(N+mat3(model)*vec3((veil.yz-.5)*film*.010,0.));
    float cosine=clamp(dot(N,V),0.,1.);
    float f=mix(reflectance,1.,pow(1.-cosine,5.));
    vec3 reflected=reflect(-V,N);
    seed=hash(uint(gl_FragCoord.x)*59077u+uint(gl_FragCoord.y)*71993u);
    vec2 xi=fract(stratum+vec2(rand(),rand()));
    float radius=roughness*roughness+.012*haze;
    vec3 ray=cosineDir(reflected,xi.x*radius*radius,TAU*xi.y);
    vec3 value=reflectMode!=0 ? pathRadiance(p+N*.0009,ray,roughness,.08):reflectedSky(ray,roughness);
    vec3 scatter=ambient+sunlight*max(dot(sun,N),0.)*.19;
    // Fresnel reflection and straight-through transmission in linear light.
    outColor=vec4(f*value+(1.-f)*haze*scatter,f+(1.-f)*haze);
}
