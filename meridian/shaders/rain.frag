#version 430
layout(early_fragment_tests) in;
in vec2 st;
flat in vec3 energy;
out vec4 outColor;
void main(){
    float core=1.-st.x*st.x;
    float edge=1.-smoothstep(.56,1.,abs(st.y));
    outColor=vec4(core*core*edge*energy,0.);
}
