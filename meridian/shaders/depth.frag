#version 430
// Cutout lettering must use the exact same coverage test as the surface.
#include "cutouts.glsl"
uniform sampler2D typeMap;
in float opacity;
in vec2 uv;
flat in int kind;
#ifdef FILM_SIGNALS
#include "motion.glsl"
in vec3 n;
in vec4 futureClip;
in vec3 clipStep;
flat in float matte;
uniform bool validMotion, futureOnly;
uniform sampler2D futureInv;
uniform vec2 filmSize;
layout(location=0) out vec4 geometry;
layout(location=1) out vec4 selection;

// Reciprocal camera depth is affine on a projected triangle. Predict it
// independently at each pixel centre of the following shutter's footprint.
// A nearer blocker or a hole in a cutout must not validate the trajectory.
float support(vec3 point,vec3 dx,vec3 dy){
    vec3 plane=cross(dx,dy);
    if(abs(plane.z)<1.e-9)return 0.;
    vec2 gradient=-plane.xy/plane.z;
    vec2 lower=floor(point.xy-.5);
    vec2 blend=point.xy-.5-lower;
    float result=0.;
    for(int i=0;i<4;i++){
        vec2 off=vec2(i&1,i>>1);
        vec2 cell=lower+off;
        if(any(lessThan(cell,vec2(0.)))||any(greaterThanEqual(cell,filmSize)))continue;
        float predicted=point.z+dot(gradient,cell+.5-point.xy);
        float hit=texelFetch(futureInv,ivec2(cell),0).r;
        vec2 part=mix(1.-blend,blend,off);
        if(hit>0. && abs(hit-predicted)<=.0003*hit+.015*length(gradient))
            result+=part.x*part.y;
    }
    return clamp(result,0.,1.);
}
#endif
void main(){
    if(opticalKind(kind))discard;
#ifdef FILM_SIGNALS
    float invZ=1./max(1.e-8,futureClip.w);
    vec2 flow=flowPixels(clipStep,invZ,filmSize);
    vec3 point=vec3(gl_FragCoord.xy+flow,invZ);
    vec3 dx=dFdx(point),dy=dFdy(point);
#endif
    if(hasMasks && imported(kind) && removed(kind-32,uv,opacity))discard;
    if(kind==6&&texture(typeMap,uv).r<.41)discard;
#ifdef FILM_SIGNALS
    if(futureOnly){
        geometry=vec4(gl_FragCoord.w,0.,0.,0.);
        return;
    }
    // Raw flow remains useful at an occlusion, so expose support separately.
    bool valid=validMotion && futureClip.w>.00001 && abs(futureClip.z)<=futureClip.w
        && all(greaterThanEqual(point.xy,vec2(0.))) && all(lessThanEqual(point.xy,filmSize));
    vec2 delta=valid?flow:vec2(0.);
    float seen=valid?support(point,dx,dy):0.;
    geometry=vec4(1./gl_FragCoord.w,delta.x,-delta.y,float(valid)+seen);
    selection=vec4(n*inversesqrt(max(dot(n,n),1.e-20)),matte);
#endif
}
