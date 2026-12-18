#version 430
invariant gl_Position;
uniform mat4 viewProjection, model;
in vec3 position, normal, color;
in vec2 coords;
in vec3 secondaryCoords;
in float material;
in vec4 irradiance;
out vec3 p, localPoint, n, tint;
out vec4 gi;
out vec2 uv, aoUV;
out float opacity;
flat out int kind;
void main(){
    p=(model*vec4(position,1)).xyz;
    gl_Position=viewProjection*vec4(p,1.);
    n=mat3(model)*normal;
    localPoint=position;
    tint=color;
    uv=coords;
    aoUV=secondaryCoords.xy;
    opacity=secondaryCoords.z;
    kind=int(material+.5);
    gi=irradiance;
    if(kind==6 || kind==16)gl_Position.z-=.00000031*gl_Position.w;
}
