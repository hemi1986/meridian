#version 430
uniform sampler2D hdr;
uniform float gain;
in vec2 st;
out vec4 outColor;
void main(){
    vec3 rgb=texelFetch(hdr,ivec2(gl_FragCoord.xy),0).rgb;
    // The accumulation alpha lane stores sum ||Li/n||^2. Keep the colour
    // moment linear so both display transforms see the same reconstructed light.
    vec3 part=rgb*gain;
    outColor=vec4(part,dot(part*part,vec3(.2126,.7152,.0722)));
}
