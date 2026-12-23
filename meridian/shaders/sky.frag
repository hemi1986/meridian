#version 430
#include "planet.glsl"
in vec2 st;
uniform vec3 axisX,axisY,axisZ;
uniform vec2 pixel;
uniform float skyMip;
out vec4 outColor;
void main(){
    vec2 loc=st*2.-1.+pixel;
    vec3 dir=normalize(axisZ+loc.x*axisX+loc.y*axisY);
    vec3 skyLight=earth(dir,skyMip);
#ifdef LIGHTNING
    skyLight+=discharge(boltEye,dir);
#endif
    outColor=vec4(skyLight,1.);
}
