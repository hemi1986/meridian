#version 430
uniform mat4 model,viewProjection;
in vec3 position,normal,color;
in vec2 coords;
in float material;
out vec3 p,normalWorld,tint;
out vec2 properties;
flat out int kind;
void main(){
    p=(model*vec4(position,1.)).xyz;
    normalWorld=mat3(model)*normal;
    tint=color;
    kind=int(material+.5);
    properties=coords;
    gl_Position=viewProjection*vec4(p,1.);
}
