#version 430
// Cutout lettering must use the exact same coverage test as the surface.
#include "cutouts.glsl"
uniform sampler2D typeMap;
in float opacity;
in vec2 uv;
flat in int kind;
#ifdef FILM_SIGNALS
in vec3 n;
in vec4 futureClip;
flat in float matte;
uniform bool validMotion;
uniform vec2 filmSize;
layout(location=0) out vec4 geometry;
layout(location=1) out vec4 selection;
#endif
void main(){
    if(hasMasks && imported(kind) && removed(kind-32,uv,opacity))discard;
    if(kind==6&&texture(typeMap,uv).r<.41)discard;
#ifdef FILM_SIGNALS
    // Current coverage comes from the actual alpha-tested camera sample.
    // Forward displacement uses the corresponding time and point on the lens.
    bool valid=validMotion && futureClip.w>.00001 && all(lessThanEqual(abs(futureClip.xy),vec2(futureClip.w)));
    vec2 delta=valid?(futureClip.xy/futureClip.w*.5+.5)*filmSize-gl_FragCoord.xy:vec2(0.);
    geometry=vec4(1./gl_FragCoord.w,delta.x,-delta.y,float(valid));
    selection=vec4(n*inversesqrt(max(dot(n,n),1.e-20)),matte);
#endif
}
