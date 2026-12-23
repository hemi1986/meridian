#version 430
// Pinhole projections use the same local triangles at two absolute times.
in vec3 position, normal, color, future;
in vec2 coords;
in float material, alpha;
uniform mat4 viewProjection, model, nextProjection, nextModel;
out vec3 world, n, tint;
out vec4 clipStepDepth;
out vec2 uv;
out float opacity;
flat out int kind;
void main(){
    vec4 p=model*vec4(position,1);
    world=p.xyz;
    n=mat3(model)*normal;
    tint=color;
    uv=coords;
    kind=int(material+.5);
    opacity=alpha;
    // Keep the order of the two matrix products identical for both times.
    precise vec4 current=viewProjection*p;
    precise vec4 later=nextProjection*(nextModel*vec4(future,1));
    gl_Position=current;
    clipStepDepth=vec4(later.xyw-current.xyw,later.w);
    if(kind==6||kind==16) gl_Position.z-=.00000031*gl_Position.w;
}
