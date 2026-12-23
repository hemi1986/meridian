#version 430
invariant gl_Position;
#ifdef LAKE_WATER
#include "waves.glsl"
out float lakeRise;
#endif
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
#ifdef FILM_SIGNALS
uniform mat4 nextProjection,nextModel;
in vec3 nextPosition;
uniform bool futureOnly;
uniform sampler2D pickMask;
uniform bool staticDraw,selectedObject;
uniform float futureTime;
out vec4 futureClip;
out vec3 clipStep;
flat out float matte;
#endif
out float opacity;
flat out int kind;
#ifdef IMPRESSIONS
uniform int selfIndex,pressCount;
uniform ivec3 pressTarget[8];
flat out uint pressBits;
#endif
// Both the film and its forward vectors use the same bend at a given time.
vec3 windPoint(vec3 pos,float clockTime){
#ifdef LAKE_WATER
    if(int(material+.5)==204){
        vec2 d=abs(secondaryCoords.xz);
        float cell=.125+.094*max(0.,max(d.x,d.y)-6.);
        pos.y+=waveDisplacement(pos.xz,clockTime,coords,airFlow.xy,cell);
    }
#endif
    if(int(material+.5)==201 && dot(airFlow.xy,airFlow.xy)>.0001){
        float speed=length(airFlow.xy);
        vec2 axis=airFlow.xy/speed;
        vec2 drift=pos.xz-airFlow.xy*clockTime;
        float gust=sin(dot(drift,vec2(.73,.41))+.53*sin(dot(drift,vec2(.35,-.28))));
        float flicker=sin(6.39*clockTime+dot(pos,vec3(3.21,4.7,1.46)));
        float weight=coords.y*coords.y;
        float x=weight*min(.054,.013*speed)*(.68+gust*airFlow.z+.28*flicker);
        pos.xz+=axis*x+vec2(-axis.y,axis.x)*(.32*x*flicker);
        pos.y-=abs(x)*(.21+.11*gust);
    }
    return pos;
}
void main(){
    p=(model*vec4(position,1)).xyz;
    n=mat3(model)*normal;
    vec3 surfacePoint=position;
    int original=gl_VertexID;
#ifdef STATIC_COPIES
    int base=-1;
    if(useCopies){
        dmat4 m=placement[placementIndex];
        // Match the CPU's double-precision transform before casting to the
        // float mesh. The packed offset in m[3][3] affects only w.
        p=vec3((m*dvec4(position,1.)).xyz);
        n=vec3(dmat3(m)*dvec3(normal));
        surfacePoint=p;
        original+=int(m[3][3]);
        base=original*(CIRCUITS+1);
    }
#endif
#ifdef IMPRESSIONS
    pressBits=0u;
    for(int i=0;i<pressCount;i++){
        ivec3 key=pressTarget[i];
        if(selfIndex==key.x && original>=key.y && original<key.z)pressBits|=(1u<<i);
    }
#endif
#ifdef FILM_SIGNALS
    vec3 future=staticDraw?p:(nextModel*vec4(nextPosition,1.)).xyz;
    futureClip=nextProjection*vec4(windPoint(future,futureTime),1.);
    matte=staticDraw?texelFetch(pickMask,ivec2(original&1023,original>>10),0).r:float(selectedObject);
#endif
#ifdef LAKE_WATER
    float rest=p.y;
#endif
    p=windPoint(p,fieldTime);
#ifdef LAKE_WATER
    lakeRise=p.y-rest;
#endif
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
#ifdef FILM_SIGNALS
    // Interpolate the displacement with the current perspective weights.
    // Stationary points then contribute literal zero before rasterization.
    clipStep=futureClip.xyw-gl_Position.xyw;
    if(futureOnly)gl_Position=futureClip;
#endif
    if(kind==6 || kind==16)gl_Position.z-=.00000031*gl_Position.w;
}
