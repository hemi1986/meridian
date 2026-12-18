#version 430
uniform mat4 model, viewProjection;
uniform vec2 extent;
out vec3 p;
out vec2 q;
const vec2 corners[6] = vec2[6](vec2(-1,-1),vec2(1,-1),vec2(-1,1),vec2(1,-1),vec2(1,1),vec2(-1,1));
void main() {
    q=corners[gl_VertexID]*extent;
    p=(model*vec4(q,0.,1.)).xyz;
    gl_Position=viewProjection*vec4(p,1.);
}
