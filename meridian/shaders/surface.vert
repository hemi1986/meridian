#version 430
invariant gl_Position;
#ifdef STATIC_COPIES
#ifndef CIRCUITS
#define CIRCUITS 0
#endif
// GI stays in the expanded world's vertex order. Preserve a different
// irradiance (and switchable emission) for every occurrence of the mesh.
layout(std430,binding=8) readonly buffer Placements { dmat4 placement[]; };
layout(std430,binding=9) readonly buffer Baked { vec4 worldLight[]; };
in uint placementIndex;
uniform bool useCopies;
#endif
uniform mat4 viewProjection, model;
uniform float fieldTime;
uniform vec3 airFlow;
in vec3 position, normal, color;
in vec2 coords;
in vec3 secondaryCoords;
in float material;
in vec4 irradiance;
flat out float luminosity;
#if CIRCUITS > 0
uniform vec4 powerLevels;
in vec4 band0;
#endif
#if CIRCUITS > 1
in vec4 band1;
#endif
#if CIRCUITS > 2
in vec4 band2;
#endif
#if CIRCUITS > 3
in vec4 band3;
#endif
out vec3 p, localPoint, n, tint;
out vec4 gi;
out vec2 uv, aoUV;
out float opacity;
flat out int kind;
void main(){
    p=(model*vec4(position,1)).xyz;
    n=mat3(model)*normal;
    vec3 surfacePoint=position;
#ifdef STATIC_COPIES
    int base=-1;
    if(useCopies){
        dmat4 m=placement[placementIndex];
        // Match the CPU's double-precision transform before casting to the
        // float mesh. The packed offset in m[3][3] affects only w.
        p=vec3((m*dvec4(position,1.)).xyz);
        n=vec3(dmat3(m)*dvec3(normal));
        surfacePoint=p;
        base=(int(m[3][3])+gl_VertexID)*(CIRCUITS+1);
    }
#endif
    // The depth and colour passes share this vertex path. Root vertices
    // (v=0) are exactly fixed. Gusts travel across the site in world space.
    if(int(material+.5)==201 && dot(airFlow.xy,airFlow.xy)>.0001){
        float speed=length(airFlow.xy);
        vec2 axis=airFlow.xy/speed;
        vec2 drift=p.xz-airFlow.xy*fieldTime;
        float gust=sin(dot(drift,vec2(.73,.41))+.53*sin(dot(drift,vec2(.35,-.28))));
        float flicker=sin(6.39*fieldTime+dot(p,vec3(3.21,4.7,1.46)));
        float weight=coords.y*coords.y;
        float x=weight*min(.054,.013*speed)*(.68+gust*airFlow.z+.28*flicker);
        p.xz+=axis*x+vec2(-axis.y,axis.x)*(.32*x*flicker);
        p.y-=abs(x)*(.21+.11*gust);
    }
    gl_Position=viewProjection*vec4(p,1.);
    localPoint=material>=160.?secondaryCoords:surfacePoint;
    tint=color;
    uv=coords;
    aoUV=secondaryCoords.xy;
    opacity=secondaryCoords.z;
    kind=int(material+.5);
    luminosity=1.;
#ifdef STATIC_COPIES
    if(base>=0){
        gi=worldLight[base];
#if CIRCUITS > 0
        float circuit=worldLight[base+1].w;
        if(circuit>.5)luminosity=powerLevels[int(circuit)-1];
        for(int i=0;i<CIRCUITS;i++)gi.rgb+=worldLight[base+1+i].rgb*powerLevels[i];
#endif
    }else
#endif
    {
    gi=irradiance;
#if CIRCUITS > 0
    if(band0.w>.5)luminosity=powerLevels[int(band0.w)-1];
    gi.rgb+=band0.rgb*powerLevels.x;
#endif
#if CIRCUITS > 1
    gi.rgb+=band1.rgb*powerLevels.y;
#endif
#if CIRCUITS > 2
    gi.rgb+=band2.rgb*powerLevels.z;
#endif
#if CIRCUITS > 3
    gi.rgb+=band3.rgb*powerLevels.w;
#endif
    }
    if(kind==6 || kind==16)gl_Position.z-=.00000031*gl_Position.w;
}
