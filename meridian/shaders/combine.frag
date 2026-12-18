#version 430
uniform sampler2D hdr;
uniform float gain;
in vec2 st;
out vec4 outColor;
void main(){
    vec3 rgb=texelFetch(hdr,ivec2(gl_FragCoord.xy),0).rgb;
    outColor=vec4(rgb*gain,1.);
}
