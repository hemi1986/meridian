#version 430
// Cutout lettering must use the exact same coverage test as the surface.
#include "cutouts.glsl"
uniform sampler2D typeMap;
in float opacity;
in vec2 uv;
flat in int kind;
void main(){
    if(hasMasks && imported(kind) && removed(kind-32,uv,opacity))discard;
    if(kind==6&&texture(typeMap,uv).r<.41)discard;
}
