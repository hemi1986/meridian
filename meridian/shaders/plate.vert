#version 430
uniform mat4 viewProjection,model;
in vec3 position,normal;
in vec2 coords;
out vec3 p,n;
out vec2 uv;
void main(){
    p=(model*vec4(position,1.)).xyz;
    n=mat3(model)*normal;
    uv=coords;
    gl_Position=viewProjection*vec4(p,1.);
}
